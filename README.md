# Home Assistant integration for BenQ projectors

![Python][python-shield]
[![GitHub Release][releases-shield]][releases]
[![License][license-shield]][license]
[![Maintainer][maintainer-shield]][maintainer]
[![Home Assistant][homeassistant-shield]][homeassistant]
[![Marketplace][marketplace-shield]][marketplace]  
[![GitHub Sponsors][github-shield]][github]
[![BuyMeCoffee][buymecoffee-shield]][buymecoffee]

## Introduction

A Home Assistant integration to control BenQ projectors via the serial or network interface
including serial to network bridges such as [esp-link](https://github.com/jeelabs/esp-link).

<img src="https://raw.githubusercontent.com/rrooggiieerr/homeassistant-benqprojector/main/Screenshot%201b.png" style="width: 50%;"/>

## Features

* Connects to a BenQ projector over serial or network interface
* Sending commands to projectors
* Reading the projector status
* Uses asynchronous IO

## Protocol

BenQ projectors and flat panels with a serial port can support one of three protocols. This
integration supports BenQ projectors in the L, P, T, W and X series, and likely others.

This integration works if your projector supports the following command structure:

```
<CR>*<key>=<value>#<CR>
```

Where `<CR>` is a Carriage Return

Examples:  
Power on   : `<CR>*pow=on#<CR>`  
Power off  : `<CR>*pow=off#<CR>`  
Change source to HDMI: `<CR>*sour=hdmi#<CR>`  

### PJLink

This integration does **not** implement the PJLink protocol, but a proprietary BenQ protocol
instead. The PJLink protocol is covered by it's own [PJLink integration](https://www.home-assistant.io/integrations/pjlink/).

## Hardware

### Serial port

I'm using a generic serial to USB converter to connect to my projector. The projector has a male
DB9 connector, thus you need a female connector on your USB converter.

You can look up and change the baud rate in the menu of your BenQ projector.

### Network connected projectors

The commands as described above also work over a network connection. Although I don't own such a
projector I have implemented the network functionality using a serial to WiFi bridge. The network
support for integrated networked BenQ projectors is thus experimental. Let me know if your network
connected BenQ projector works.

Example of a serial to WiFi bridge using a serial to TTL converter and a Wemos C3 Mini:

<img src="https://raw.githubusercontent.com/rrooggiieerr/homeassistant-benqprojector/main/serial%20to%20network%20bridge.png" style="width: 25%;"/>

It has to be said that a direct serial connection to the projector is much more responsive than
using a serial to WiFi bridge. Maybe this is different on an integrated networked BenQ projector or
using ethernet instead of WiFi.

## Supported projectors

The following projectors are known to work:

* HT4550i
* MS521P
* MW519
* TH585
* TK800m
* W600L
* W1070
* W1100
* W1110
* W1140
* W1250
* W4000i
* W4100i
* X3000i

The following projectors are not tested but use the same protocol according to the documentation:

Others in the L, P, T, W and X Series

Not supported:

* RP552
* RP552H
* RP840G
* RP653
* RP703
* RP750
* RP750K
* RP652
* RP702
* RP790S
* RP705H

Please let me know if your projector is also supported by this Home Assistant integration so I can
improve the overview of supported projectors.

<!-- ha-marketplace:exclude-start -->
## Installation

This integration requires Home Assistant 2026.12 or later.

### Marketplace

The recommended way to install this Home Assistant integration is by using [Marketplace][marketplace].
Select the following button to open the integration directly on the Marketplace page.

[![Install BenQ Projector from Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=rrooggiieerr&repository=homeassistant-benqprojector&category=integration)

Or follow these steps:

1. In Home Assistant, go to **Settings** > **Marketplace**.
2. Search for `BenQ Projector`.
3. Open the **BenQ Projector** repository page and select **Install**.
4. Confirm the installation.
5. Restart Home Assistant.

### Manual installation

1. Copy the `custom_components/benqprojector` directory of this repository into the `config/custom_components/` directory of your Home Assistant installation.
2. Restart Home Assistant.

<!-- ha-marketplace:exclude-end -->

## Adding a new BenQ projector

1. Go to [**Settings** > **Devices & services**](https://my.home-assistant.io/redirect/integrations).
2. In the lower-right corner, select [**Add integration**](https://my.home-assistant.io/redirect/config_flow_start?domain=benqprojector).
3. From the list, select **BenQ Projector**.
4. Select the serial port or enter the path.
5. Enter the baud rate.
6. Select **Submit**.

If the wiring is right, the BenQ projector is added to **Devices & services**.
If it isn't, you get a "Failed to connect" error.

Some projectors need to be powered on to detect the model and for the integration to work.

## Actions

The integration supports actions so commands can be send which are (not yet) implemented.

`benqprojector.send` This action allows you to send commands with or without action to your BenQ
Projector. To get the current state of a setting use `?` as the action.

```
action: benqprojector.send
data:
  device_id: 1481637509cb0c89ea1582e195fe6370
  command: "pow"
  action: "?"
```

`benqprojector.send_raw` This action allows you to send any raw command to your BenQ Projector. The
command needs to include the `*` and `#` prefix and suffix.

```
action: benqprojector.send_raw
data:
  device_id: 1481637509cb0c89ea1582e195fe6370
  command: "*pow=?#"
```

## Contributing and supporting this project

Are you enjoying this Home Assistant integration?
There are several ways you can contribute to the project, help other users, or support my work.

### Contribute your projector model configuration

For increased support of your specific BenQ projector model you can contribute the configuration of
your projector to the underlying [BenQ projector library](https://github.com/rrooggiieerr/benqprojector.py)

Follow [these instruction](https://github.com/rrooggiieerr/benqprojector.py#detecting-your-projector-capabilities)
on how to do so.

### Contribute a translation

Would you like to use this integration in your own language?
You can help by adding a translation file to the `custom_components/benqprojector/translations` directory and submitting it in a pull request.

For more information, see [translating Home Assistant integrations](https://contributors.home-assistant.io/core/integrations/translations/).

### Star this integration

Help other Home Assistant and BenQ Projector users discover this integration by starring the GitHub repository.
Select **Star** in the upper-right corner of the [GitHub repository page](https://github.com/rrooggiieerr/homeassistant-benqprojector).

### Support my work

I’ve put a lot of time and effort into developing and maintaining this integration.
If you find it useful, please consider supporting its continued development by [sponsoring me on GitHub][github] or [buying me a coffee ☕️][buymecoffee].

Your support is greatly appreciated and helps keep me motivated to continue developing and maintaining this integration!

[![GitHub Sponsors][github-shield]][github]
[![BuyMeCoffee][buymecoffee-shield]][buymecoffee]

### Home Assistant support

Need some hands-on help with Home Assistant?
[Book a one-hour Q&A session](https://buymeacoffee.com/rrooggiieerr/e/447353) and I'll help you solve your Home Assistant-related questions.

Examples of what we can cover in one hour:

- A walkthrough of where to find things in the Home Assistant UI
- Installing and configuring a Home Assistant integration
- Explaining and creating scenes
- Explaining and creating a simple automation
- Installing a <abbr title="Zigbee Home Automation">ZHA</abbr> quirk to make an unsupported Zigbee device work with Home Assistant

For more complex issues, like recovering a crashed Home Assistant installation or providing support for Home Assistant integration developers, I may be able to help as well.
These requests can require more than one hour and may need to be arranged separately.

### Hire me

Would you like a Home Assistant integration developed for your product, or do you need an experienced Python developer for your project?

I'm available for freelance development work.
You can find my contact details on [my GitHub profile](https://github.com/rrooggiieerr).

[python-shield]: https://img.shields.io/badge/python-3670A0?style=for-the-badge&logo=python&logoColor=ffdd54
[releases]: https://github.com/rrooggiieerr/homeassistant-benqprojector/releases
[releases-shield]: https://img.shields.io/github/v/release/rrooggiieerr/homeassistant-benqprojector?style=for-the-badge
[license]: ./LICENSE.md
[license-shield]: https://img.shields.io/github/license/rrooggiieerr/homeassistant-benqprojector?style=for-the-badge
[maintainer]: https://github.com/rrooggiieerr
[maintainer-shield]: https://img.shields.io/badge/MAINTAINER-%40rrooggiieerr-41BDF5?style=for-the-badge
[homeassistant]: https://www.home-assistant.io/
[homeassistant-shield]: https://img.shields.io/badge/home%20assistant-%2341BDF5.svg?style=for-the-badge&logo=home-assistant&logoColor=white
[marketplace]: https://www.home-assistant.io/integrations/marketplace/
[marketplace-shield]: https://img.shields.io/badge/Marketplace-Default-41BDF5.svg?style=for-the-badge
[buymecoffee]: https://www.buymeacoffee.com/rrooggiieerr
[buymecoffee-shield]: https://img.shields.io/badge/Buy%20Me%20a%20Coffee-ffdd00?style=for-the-badge&logo=buy-me-a-coffee&logoColor=black
[github]: https://github.com/sponsors/rrooggiieerr
[github-shield]: https://img.shields.io/badge/sponsor-30363D?style=for-the-badge&logo=GitHub-Sponsors&logoColor=%23EA4AAA
