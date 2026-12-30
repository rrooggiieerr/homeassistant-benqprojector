# Home Assistant integration for BenQ projectors over serial (RS-232) or network

![Python][python-shield]
[![GitHub Release][releases-shield]][releases]
[![License][license-shield]][license]
[![Maintainer][maintainer-shield]][maintainer]
[![Home Assistant][homeassistant-shield]][homeassistant]
[![Marketplace][marketplace-shield]][marketplace]  
[![GitHub Sponsors][github-shield]][github]
[![BuyMeCoffee][buymecoffee-shield]][buymecoffee]

## Introduction

Control your **[BenQ](https://www.benq.com/)** projector from Home Assistant over its serial (RS-232) port or its network port.
Serial to network bridges, like [esp-link](https://github.com/jeelabs/esp-link), are supported too.

<img src="https://raw.githubusercontent.com/rrooggiieerr/homeassistant-benqprojector/main/Screenshot%201b.png" alt="The BenQ projector device page in Home Assistant" style="width: 50%;"/>

## Features

- Set up and configured from the UI.
- Asynchronous, built on the [BenQ projector library](https://github.com/rrooggiieerr/benqprojector.py).
- Connects over serial (RS-232), the network port of the projector, or a serial to network bridge.
- Detects the projector model and loads the matching configuration.
- Media player to turn the projector on and off, select the source, and control the volume and mute.
- Entities for the settings the projector model supports, like the picture mode, aspect ratio, brightness, keystone, and lamp mode.
  Many are disabled by default.
- Sensors for lamp time, fan speeds, internal temperature and menu status on supported models.
- Reconfigure the serial port or baud rate without removing the projector.
- Send any command to the projector with the **Send command** and **Send Raw command** actions.

## Use cases

- Turn on the projector and select the right source from your dashboards, with voice assistants, or when your media player starts playing.
- Lower the projection screen and dim the lights when the projector turns on, and raise the screen again when it turns off.
- Switch the picture mode, like a bright mode during the day and a cinema mode in the evening.
- Get a notification when the lamp time gets close to the end of the lamp's life.
- Change settings that are otherwise hidden in the projector menu, like the keystone, the color temperature, and the standby settings.

## Supported devices

### Supported protocol

BenQ projectors and flat panels with a serial port support one of three protocols.
This integration supports the protocol that BenQ projectors in the L, P, T, W, and X series use, and likely others.

If your projector supports the following command structure, this integration works:

```text
<CR>*<key>=<value>#<CR>
```

`<CR>` is a carriage return.
For example:

- Power on: `<CR>*pow=on#<CR>`
- Power off: `<CR>*pow=off#<CR>`
- Change the source to HDMI: `<CR>*sour=hdmi#<CR>`

This integration doesn't implement the PJLink protocol.
For projectors that support PJLink, see the [PJLink integration](https://www.home-assistant.io/integrations/pjlink/).

### Tested devices

The following projectors are known to work:

- HT4550i
- MS521P
- MW519
- TH585
- TK800m
- W600L
- W1070, W1100, W1110, W1140, and W1250
- W4000i and W4100i
- X3000i

### Untested devices

Other projectors in the L, P, T, W, and X series aren't tested, but use the same protocol according to their documentation.
[Let me know](https://github.com/rrooggiieerr/homeassistant-benqprojector/issues/new?template=supported_projector.yml) if your projector works, so I can add it to the list of tested devices.

### Unsupported devices

The following BenQ flat panels use another protocol and are not supported:

- RP552 and RP552H
- RP652, RP653, and RP840G
- RP702, RP703, and RP705H
- RP750 and RP750K
- RP790S

## Prerequisites

### USB to serial adapter

If your projector has a serial port, use a USB to serial adapter to connect it.
The projector has a male DB9 connector, so you need a female connector on the adapter.

You can look up and change the baud rate in the menu of the projector.

### Network port

The commands also work over the network port of projectors that have one.
Connect the projector to your network and use `socket://IP_ADDRESS:8000` as the serial port.

Support for projectors with a network port is experimental, because I don't own one.
[Let me know](https://github.com/rrooggiieerr/homeassistant-benqprojector/issues/new?template=supported_projector.yml) if your projector works.

### Serial to network bridge

A serial to network bridge is useful when the projector is not close to your Home Assistant server.
Configure the bridge for the baud rate of the projector, and use `socket://IP_ADDRESS:PORT` or `rfc2217://IP_ADDRESS:PORT` as the serial port, depending on which protocol the bridge supports.

Example of a serial to Wi-Fi bridge built with a serial to <abbr title="transistor-transistor logic">TTL</abbr> converter and a Wemos C3 Mini:

<img src="https://raw.githubusercontent.com/rrooggiieerr/homeassistant-benqprojector/main/serial%20to%20network%20bridge.png" alt="Serial to Wi-Fi bridge built with a Wemos C3 Mini" style="width: 25%;"/>

A direct serial connection responds much faster than a serial to Wi-Fi bridge.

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

## Configuration

### Add a projector

Some projectors can't be detected while they're off.
Turn on the projector before you add it.

1. Go to [**Settings** > **Devices & services**](https://my.home-assistant.io/redirect/integrations).
2. In the lower-right corner, select [**Add integration**](https://my.home-assistant.io/redirect/config_flow_start?domain=benqprojector).
3. From the list, select **BenQ Projector**.
4. Enter the following parameters:
   - **Serial port**: The serial port the projector is connected to.
     Select it from the list, or enter its path, like `/dev/ttyUSB0`, or a URL, like `socket://IP_ADDRESS:8000`.
   - **Baud rate**: The baud rate that is configured in the menu of the projector.
5. Select **Submit**.

If the connection works, the projector is added to **Devices & services**.
If it doesn't, you get a "Failed to connect" error.

### Options

To change the options, go to [**Settings** > **Devices & services**](https://my.home-assistant.io/redirect/integrations), select **BenQ Projector**, and select the cogwheel next to the projector.

- **Interval**: How often, in seconds, the integration reads the state of the projector.
  The default is 5 seconds.

### Reconfigure

To change the serial port or baud rate, go to [**Settings** > **Devices & services**](https://my.home-assistant.io/redirect/integrations) and select **BenQ Projector**.
Next to the projector, select the three dots (⋮) menu and select **Reconfigure**.
The integration checks that it's the same projector, so your entities and automations keep working.

## Supported functionality

The integration creates entities for the settings the projector model supports.
Many of them are disabled by default.
Enable the ones you need on the device page.

Most entities are only available while the projector is on.
If the projector reports its system firmware version, it appears on the device page.

### Media player

A media player to turn the projector on and off, select the source, and set, raise, lower, and mute the volume.

### Switches

Settings that are on or off, like **Blank**, **Freeze**, **Brilliant Color**, **Quick Auto Search**, **Direct Power**, **Signal Power**, **High Altitude Mode**, **LED Indicator**, and the standby settings.

### Numbers

Settings with a value, like **Brightness**, **Contrast**, **Color**, **Sharpness**, the keystone, the red, green, and blue gain and offset, **HDR Brightness**, and **Microphone Volume**.
You can also enable **Tint**, **Flesh tone**, **Gamma** and **Custom light level** on supported models.
On the W4000i and HT4550i, the numeric gamma options are 1.8 and 2.0 through 2.6 in steps of 0.1.
Set the light source mode to Custom to use **Custom light level**.

### Selects

Settings with a choice, like **Picture Mode**, **Aspect Ratio**, **Audio Source**, **Color Temperature**, **Lamp Mode**, **3D Sync**, **Projector Position**, and **Menu Position**.
Choose a **Primary calibration color** before adjusting **Calibration hue**, **Calibration saturation** or **Calibration gain**.
These settings affect the selected color in the current picture mode.

### Sensors

**Lamp Time**, or **Lamp 1 Time** and **Lamp 2 Time** on projectors with two lamps.

The W4000i and HT4550i report three fan speeds in RPM and the internal temperature while the projector is on.
For faster fan readings, set the polling interval to 1 second in the integration options.
This also changes how often other settings are checked.

### Binary sensors

Enable **On-screen menu** and **Source menu** to see whether either menu is open.

## Actions

### Send command

The `benqprojector.send` action sends a command to the projector and returns the response.
Use it for settings that have no entity.

- **Projector**: The projector to send the command to.
- **Command**: The command, like `pow`.
- **Action** (optional): The value to set, like `on`.
  Leave it empty, or use `?`, to read the current value.

```yaml
action: benqprojector.send
data:
  device_id: YOUR_DEVICE_ID
  command: pow
  action: "?"
response_variable: result
# result.response is "on"
```

### Send Raw command

The `benqprojector.send_raw` action sends a raw command to the projector and returns the response.
Use it for commands without an action, like `*up#`.
The command needs to include the `*` prefix and the `#` suffix.

- **Projector**: The projector to send the command to.
- **Command**: The raw command, like `*pow=?#`.

```yaml
action: benqprojector.send_raw
data:
  device_id: YOUR_DEVICE_ID
  command: "*pow=?#"
response_variable: result
```

## Examples

### Turn on the projector when the media player starts playing

```yaml
automation:
  - alias: Turn on the projector with the media player
    triggers:
      - trigger: state
        entity_id: media_player.living_room
        to: playing
    actions:
      - action: media_player.turn_on
        target:
          entity_id: media_player.benq_w1110
      - action: media_player.select_source
        target:
          entity_id: media_player.benq_w1110
        data:
          source: hdmi1
```

The `source` and `option` values in actions are keys, like `hdmi1` for **HDMI 1** and `cine` for **Cinema/Rec.709**.
On projectors with a single HDMI input, the key is `hdmi`.

### Switch to the cinema picture mode in the evening

```yaml
automation:
  - alias: Cinema picture mode in the evening
    triggers:
      - trigger: sun
        event: sunset
    actions:
      - action: select.select_option
        target:
          entity_id: select.benq_w1110_picture_mode
        data:
          option: cine
```

### Open the projector menu

```yaml
action: benqprojector.send
data:
  device_id: YOUR_DEVICE_ID
  command: menu
  action: "on"
```

## Data updates

The integration reads the state of the projector every 5 seconds by default.
You can change this with the **Interval** option.
While the projector is on, the integration reads the power, volume, mute, source, and the settings of the enabled entities.
While the projector is off, it only reads the power and, once, the projector position and lamp time.

## Known limitations

- Only projectors that use the protocol described in [Supported protocol](#supported-protocol) are supported.
  PJLink is not supported.
- Some projectors can't be detected while they're off.
  Turn on the projector when you add it.
- Some projectors report another model while they're off.
  For example, the W2000 reports W1110.
- Most settings can only be read and changed while the projector is on.
- A change made on the projector itself or with the remote control shows up within the interval, 5 seconds by default.
- Only one connection to the projector is possible at a time.
  Close other programs that connect to the serial port or the network port of the projector.
- Support for projectors with a network port is experimental.
- A serial to Wi-Fi bridge responds slower than a direct serial connection.

## Troubleshooting

### Failed to connect

- Check that you selected the right serial port.
- Check that the baud rate matches the baud rate in the menu of the projector.
- Check the cable and connectors.
  The projector has a male DB9 connector, so you need a female connector on the USB to serial adapter.
- For a network connection, check that the projector or bridge is connected to your network, and that the IP address and port are right.
  The network port of the projector uses port 8000.
- Close any other program that is connected to the projector.

### "Cannot detect projector model if projector is powered off"

Some projectors can't be detected while they're off.
Turn on the projector and try again.

### "This is another projector than the configured one"

When you reconfigure a projector, the integration checks that the projector on the new serial port is the same one.
Select the serial port of the projector that you're reconfiguring, or add the other projector as a new device.

### An entity is missing

Many entities are disabled by default.
Enable them on the device page.
Entities are only created for settings the projector model supports.
If your projector supports a setting that has no entity, [contribute your projector model configuration](#contribute-your-projector-model).

### The entities are unavailable

Most entities are only available while the projector is on.
While the projector is warming up or cooling down the media player is unavailable too, because the projector can't be controlled then.
If the media player stays unavailable, the projector can't be reached, for example because it's disconnected from the mains or the cable is loose.
The entities are available again as soon as the projector can be reached.

### Reporting an issue

Enable debug logging on the BenQ Projector integration page, reproduce the issue, and disable debug logging again to download the log.
Also download the diagnostics from the integration page.
These contain the settings of your projector.
Attach both to your [issue](https://github.com/rrooggiieerr/homeassistant-benqprojector/issues).

## Removing the integration

This integration follows standard integration removal.
No extra steps are required.

1. Go to [**Settings** > **Devices & services**](https://my.home-assistant.io/redirect/integrations) and select **BenQ Projector**.
2. Next to the projector you want to remove, select the three dots (⋮) menu and select **Delete**.

If you no longer need the integration, also remove its files after you've deleted all projectors:

- If you installed it through the Marketplace, go to **Settings** > **Marketplace**.
  Next to **BenQ projector**, select the three dots (⋮) menu and select **Uninstall**.
  Then restart Home Assistant.
- If you installed it manually, delete the `custom_components/benqprojector` directory and restart Home Assistant.

## Contributing and supporting this project

Are you enjoying this Home Assistant integration?
There are several ways you can contribute to the project, help other users, or support my work.

### Contribute your projector model

Is your BenQ projector supported by this Home Assistant integration but not yet listed under [Tested devices](#tested-devices)?
[Report your supported projector](https://github.com/rrooggiieerr/homeassistant-benqprojector/issues/new?template=supported_projector.yml) so I can improve the overview of supported projectors.

Is your BenQ projector model not fully supported yet?
You can help by contributing its configuration to the [BenQ projector library](https://github.com/rrooggiieerr/benqprojector.py).
See [Detecting your projector capabilities](https://github.com/rrooggiieerr/benqprojector.py#detecting-your-projector-capabilities) for how to do this.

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
