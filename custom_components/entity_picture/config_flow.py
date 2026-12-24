"""Config flow for Entity Picture."""

from pathlib import Path
from typing import Any, override
import uuid

import probatio

from homeassistant.components.file_upload import process_uploaded_file
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    ConfigSubentryFlow,
    SubentryFlowResult,
)
from homeassistant.const import CONF_ENTITY_ID
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.selector import (
    EntitySelector,
    FileSelector,
    FileSelectorConfig,
)

from . import async_get_entity
from .const import CONF_FILE, DOMAIN, FOLDER, MAX_BYTES, SUBENTRY_PICTURE

PICTURE_SELECTOR = FileSelector(
    FileSelectorConfig(accept="image/png,image/jpeg,image/gif,image/webp")
)


class PictureError(Exception):
    """The upload cannot be used; the message is a translation key."""


def _extension(data: bytes) -> str | None:
    """Tell the format from the content. SVG is left out: it can carry scripts."""
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if data.startswith((b"GIF87a", b"GIF89a")):
        return "gif"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return None


def _store(hass: HomeAssistant, file_id: str) -> str:
    """Move the upload into the picture folder and return its new name."""
    try:
        with process_uploaded_file(hass, file_id) as path:
            if path.stat().st_size > MAX_BYTES:
                raise PictureError("too_large")
            data = path.read_bytes()
    except (ValueError, OSError) as err:
        raise PictureError("upload_failed") from err
    if (extension := _extension(data)) is None:
        raise PictureError("not_an_image")
    # A new name each time: browsers only reload a picture when its URL changes.
    name = f"{uuid.uuid4().hex}.{extension}"
    try:
        Path(hass.config.path(FOLDER, name)).write_bytes(data)
    except OSError as err:
        raise PictureError("upload_failed") from err
    return name


class EntityPictureConfigFlow(ConfigFlow, domain=DOMAIN):
    """Create the single entry that holds the pictures."""

    VERSION = 1

    @classmethod
    @callback
    @override
    def async_get_supported_subentry_types(
        cls, config_entry: ConfigEntry
    ) -> dict[str, type[ConfigSubentryFlow]]:
        """Return the subentries supported."""
        return {SUBENTRY_PICTURE: PictureSubentryFlow}

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Confirm the setup."""
        if user_input is None:
            return self.async_show_form(step_id="user")
        return self.async_create_entry(title="Entity Picture", data={})


class PictureSubentryFlow(ConfigSubentryFlow):
    """Pick an entity and its picture."""

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Add a picture."""
        errors: dict[str, str] = {}
        if user_input is not None:
            entity_id = user_input[CONF_ENTITY_ID]
            if any(
                sub.data[CONF_ENTITY_ID] == entity_id
                for sub in self._get_entry().subentries.values()
            ):
                errors[CONF_ENTITY_ID] = "already_has_picture"
            elif async_get_entity(self.hass, entity_id) is None:
                errors[CONF_ENTITY_ID] = "not_supported"
            else:
                try:
                    file = await self.hass.async_add_executor_job(
                        _store, self.hass, user_input[CONF_FILE]
                    )
                except PictureError as err:
                    errors[CONF_FILE] = str(err)
                else:
                    state = self.hass.states.get(entity_id)
                    return self.async_create_entry(
                        title=state.name if state else entity_id,
                        data={CONF_ENTITY_ID: entity_id, CONF_FILE: file},
                        unique_id=entity_id,
                    )

        schema = probatio.Schema(
            {
                probatio.Required(CONF_ENTITY_ID): EntitySelector(),
                probatio.Required(CONF_FILE): PICTURE_SELECTOR,
            }
        )
        if user_input is not None:
            # The rejected upload is gone, only the entity can be offered again.
            schema = self.add_suggested_values_to_schema(
                schema, {CONF_ENTITY_ID: user_input[CONF_ENTITY_ID]}
            )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Change the picture."""
        subentry = self._get_reconfigure_subentry()
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                file = await self.hass.async_add_executor_job(
                    _store, self.hass, user_input[CONF_FILE]
                )
            except PictureError as err:
                errors[CONF_FILE] = str(err)
            else:
                return self.async_update_and_abort(
                    self._get_entry(), subentry, data_updates={CONF_FILE: file}
                )
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=probatio.Schema(
                {probatio.Required(CONF_FILE): PICTURE_SELECTOR}
            ),
            description_placeholders={"entity": subentry.data[CONF_ENTITY_ID]},
            errors=errors,
        )
