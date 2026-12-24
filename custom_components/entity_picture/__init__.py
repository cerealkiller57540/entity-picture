"""Give any entity a picture from the UI.

The picture is written into the customize values Home Assistant merges into every
state write, so it survives the updates of the integration that owns the entity.
"""

from dataclasses import dataclass
from pathlib import Path
import shutil

from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import ATTR_ENTITY_PICTURE, CONF_ENTITY_ID
from homeassistant.core import (
    CALLBACK_TYPE,
    Event,
    EventStateChangedData,
    HomeAssistant,
    callback,
)
from homeassistant.core_config import DATA_CUSTOMIZE
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.entity import Entity
from homeassistant.helpers.entity_component import DATA_INSTANCES
from homeassistant.helpers.entity_values import EntityValues
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.typing import ConfigType

from .const import CONF_FILE, DOMAIN, FOLDER, URL_BASE

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

# Media cards prefer this attribute over entity_picture when it exists.
ATTR_PICTURE_LOCAL = "entity_picture_local"

type EntityPictureConfigEntry = ConfigEntry[PictureManager]


@callback
def async_get_entity(hass: HomeAssistant, entity_id: str) -> Entity | None:
    """Return the entity object, None for states that no entity backs."""
    component = hass.data.get(DATA_INSTANCES, {}).get(entity_id.partition(".")[0])
    return component.get_entity(entity_id) if component else None


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Serve the picture folder."""
    folder = Path(hass.config.path(FOLDER))
    await hass.async_add_executor_job(lambda: folder.mkdir(exist_ok=True))
    await hass.http.async_register_static_paths(
        [StaticPathConfig(URL_BASE, str(folder), True)]
    )
    return True


async def async_setup_entry(
    hass: HomeAssistant, entry: EntityPictureConfigEntry
) -> bool:
    """Apply the pictures."""
    entry.runtime_data = manager = PictureManager(hass, entry)
    manager.async_sync()
    entry.async_on_unload(entry.add_update_listener(_async_updated))
    return True


async def async_unload_entry(
    hass: HomeAssistant, entry: EntityPictureConfigEntry
) -> bool:
    """Put the original pictures back."""
    entry.runtime_data.async_clear()
    return True


async def async_remove_entry(
    hass: HomeAssistant, entry: EntityPictureConfigEntry
) -> None:
    """Delete the uploaded files, keeping the folder the static path points to."""

    def _empty() -> None:
        folder = Path(hass.config.path(FOLDER))
        shutil.rmtree(folder, ignore_errors=True)
        folder.mkdir(exist_ok=True)

    await hass.async_add_executor_job(_empty)


async def _async_updated(hass: HomeAssistant, entry: EntityPictureConfigEntry) -> None:
    """Handle a picture added, changed or removed."""
    if unused := entry.runtime_data.async_sync():

        def _delete() -> None:
            for name in unused:
                Path(hass.config.path(FOLDER, name)).unlink(missing_ok=True)

        await hass.async_add_executor_job(_delete)


@dataclass
class _Applied:
    """What was written for one entity, and into which customize object."""

    file: str
    values: EntityValues


class PictureManager:
    """Keep the customize values in line with the config entry."""

    def __init__(self, hass: HomeAssistant, entry: EntityPictureConfigEntry) -> None:
        """Initialize."""
        self._hass = hass
        self._entry = entry
        self._applied: dict[str, _Applied] = {}
        self._unsub: CALLBACK_TYPE | None = None

    @callback
    def async_sync(self) -> set[str]:
        """Apply the differences, return the files no longer used."""
        wanted = {
            sub.data[CONF_ENTITY_ID]: sub.data[CONF_FILE]
            for sub in self._entry.subentries.values()
        }
        before = {done.file for done in self._applied.values()}
        for entity_id in self._applied.keys() - wanted.keys():
            self._restore(entity_id)
        for entity_id, file in wanted.items():
            done = self._applied.get(entity_id)
            if done is None or done.file != file:
                self._apply(entity_id, file)

        self._stop_tracking()
        if wanted:
            self._unsub = async_track_state_change_event(
                self._hass, list(wanted), self._state_changed
            )
        return before - set(wanted.values())

    @callback
    def async_clear(self) -> None:
        """Restore every entity."""
        self._stop_tracking()
        for entity_id in list(self._applied):
            self._restore(entity_id)

    @callback
    def _stop_tracking(self) -> None:
        if self._unsub:
            self._unsub()
            self._unsub = None

    @callback
    def _state_changed(self, event: Event[EventStateChangedData]) -> None:
        """Apply again after reload_core_config, which replaces the customize object.

        Comparing the object and not the picture avoids an endless loop with
        anything else that writes a picture for the same entity.
        """
        entity_id = event.data["entity_id"]
        done = self._applied.get(entity_id)
        if done and done.values is not self._hass.data[DATA_CUSTOMIZE]:
            self._apply(entity_id, done.file)

    @staticmethod
    def _attributes(entity_id: str, file: str) -> dict[str, str]:
        url = f"{URL_BASE}/{file}"
        attributes = {ATTR_ENTITY_PICTURE: url}
        if entity_id.startswith("media_player."):
            attributes[ATTR_PICTURE_LOCAL] = url
        return attributes

    @callback
    def _apply(self, entity_id: str, file: str) -> None:
        values = self._hass.data[DATA_CUSTOMIZE]
        # get() is cached: the dict it returns is the one merged into each state.
        values.get(entity_id).update(self._attributes(entity_id, file))
        self._applied[entity_id] = _Applied(file, values)
        self._write_state(entity_id)

    @callback
    def _restore(self, entity_id: str) -> None:
        done = self._applied.pop(entity_id)
        custom = done.values.get(entity_id)
        # Uncached call: the values as written in YAML.
        original = EntityValues.get.__wrapped__(done.values, entity_id)
        for key, url in self._attributes(entity_id, done.file).items():
            if custom.get(key) != url:
                continue
            if key in original:
                custom[key] = original[key]
            else:
                del custom[key]
        self._write_state(entity_id)

    @callback
    def _write_state(self, entity_id: str) -> None:
        """Publish now; an entity not loaded yet gets the picture on its first write."""
        if entity := async_get_entity(self._hass, entity_id):
            entity.async_write_ha_state()
