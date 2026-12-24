<div align="center">

<img src="https://raw.githubusercontent.com/cerealkiller57540/entity-picture/main/custom_components/entity_picture/brand/icon%402x.png" alt="Entity Picture" width="160">

# Entity Picture

**Give any Home Assistant entity its own picture, from the UI. No YAML.**

[![HACS Custom][hacs-badge]][hacs-url]
[![Release][release-badge]][release-url]
[![Validate][validate-badge]][validate-url]
[![License: MIT][license-badge]][license-url]

[![Open your Home Assistant instance and open this repository in HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=cerealkiller57540&repository=entity-picture&category=integration)

| Before | After |
| :---: | :---: |
| <img src="https://raw.githubusercontent.com/cerealkiller57540/entity-picture/main/images/before.png" alt="A media player with its default artwork" width="400"> | <img src="https://raw.githubusercontent.com/cerealkiller57540/entity-picture/main/images/after.png" alt="The same media player with a custom picture" width="400"> |

</div>

Home Assistant lets you change an entity's name and icon from its settings, but not its picture: that takes `customize:` and `entity_picture` in YAML, plus a file dropped in `www`. This integration does it with a form: pick an entity, pick a file, done.

## ✨ Features

- **Upload from the browser**: PNG, JPEG, GIF or WebP, up to 5 MB.
- **Applied immediately**, without a restart.
- **Survives restarts** and updates of the integration that owns the entity.
- **Reversible**: delete the picture and the entity gets its original one back. The uploaded file is deleted too.
- English and French.

## 📦 Installation

Requires Home Assistant **2026.12** or newer.

**HACS**: use the button above, or add `https://github.com/cerealkiller57540/entity-picture` as a custom repository of type *Integration*. Download it, then restart Home Assistant.

**Manual**: copy `custom_components/entity_picture` into your `config/custom_components` folder, then restart Home Assistant.

## 🖼️ Usage

1. Go to **Settings → Devices & services → Add integration** and choose **Entity Picture**.
2. On the integration page, click **Add picture**.
3. Choose the entity and the file.

<p>
  <img src="https://raw.githubusercontent.com/cerealkiller57540/entity-picture/main/images/add.png" alt="The Add picture form, with an entity and a file" width="330">
  <img src="https://raw.githubusercontent.com/cerealkiller57540/entity-picture/main/images/integration.png" alt="The integration page listing the pictures" width="470">
</p>

Each picture is listed on the integration page: the cog changes it, the menu deletes it.

### Where does the picture show up?

Wherever the frontend reads `entity_picture`, for instance:

- **Tile** card, with **Show entity picture** turned on (`show_entity_picture: true`);
- **Entities** and **Glance** cards;
- **media player** cards.

Custom cards decide for themselves: one that ignores `entity_picture` keeps showing its icon.

## ⚠️ Good to know

- **The picture is static.** On a media player it replaces the artwork of whatever is playing.
- **Pictures are served without authentication**, under a random file name, like files in `www`. Do not upload anything private.
- **Renaming an entity ID** detaches its picture: delete it and add it again.
- **SVG is not accepted**, because an SVG file can contain scripts.
- **How it works**: the picture is written into the in-memory `customize` values that Home Assistant merges into every state. Your YAML files are never touched, but this is an internal mechanism, so a future Home Assistant release could require an update here.

## 🐾 Support this project

If you enjoy this integration, please consider donating to **Quatre Pattes**, an animal rescue organization.

[![Sauver des animaux](https://img.shields.io/badge/🐾%20Sauver%20des%20animaux-Faire%20un%20don-ff69b4?style=for-the-badge)](https://www.four-paws.org/)

> 💛 No need to support me — just help the animals. Thank you!

## 📄 License

[MIT License][license-url]

[hacs-badge]: https://img.shields.io/badge/HACS-Custom-orange.svg?style=for-the-badge
[hacs-url]: https://hacs.xyz
[release-badge]: https://img.shields.io/github/v/release/cerealkiller57540/entity-picture?style=for-the-badge
[release-url]: https://github.com/cerealkiller57540/entity-picture/releases
[validate-badge]: https://img.shields.io/github/actions/workflow/status/cerealkiller57540/entity-picture/validate.yml?branch=main&style=for-the-badge&label=validate
[validate-url]: https://github.com/cerealkiller57540/entity-picture/actions/workflows/validate.yml
[license-badge]: https://img.shields.io/badge/License-MIT-blue.svg?style=for-the-badge
[license-url]: https://github.com/cerealkiller57540/entity-picture/blob/main/LICENSE
