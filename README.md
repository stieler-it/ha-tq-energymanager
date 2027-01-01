# TQ-Automation Energy Manager for Home Assistant

Read the energy meter values of a [TQ-Automation Energy Manager](https://www.tq-group.com/) (EM100, EM210, EM300 or EM420) in Home Assistant through its local JSON API.

Use it to see how much power you draw from and feed into the grid, and to add your grid energy to the Energy dashboard.

<!-- ha-marketplace:exclude-start -->

[![Open your Home Assistant instance and open this repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=stieler-it&repository=ha-tq-energymanager&category=integration)

## Installation

Open the Marketplace in Home Assistant (**Settings** > **Marketplace**), search for **TQ-Automation Energy Manager**, and install it.
You can also use the badge above, or install it through [HACS](https://hacs.xyz/) as a custom repository: `stieler-it/ha-tq-energymanager` with the type **Integration**.

After the installation, restart Home Assistant if the Marketplace asks you to.

<!-- ha-marketplace:exclude-end -->

## Use cases

- Track how much energy you draw from and feed into the grid in the Energy dashboard.
- Start the dishwasher or charge your car while your solar system feeds power into the grid.
- Get a notification when your home draws an unusual amount of power.

## Supported devices

- TQ-Automation Energy Manager 100 and 210 (EM100, EM210), based on the specification, not yet confirmed on a real device
- TQ-Automation Energy Manager 300 (EM 300)
- B-control Energy Manager EM-300
- Kostal EM300LR
- TQ-Automation Energy Manager 420 (EM420), confirmed with software 3.5.0

Other models are not supported. The EM400 and EM410 may use the same interface as the EM420, but nobody has tested them with this integration yet.

## Prerequisites

1. Make sure your Energy Manager is connected to your network and reachable from Home Assistant.
2. Find the IP address or hostname of your Energy Manager, for example in your router.
3. Have the serial number and the password of your Energy Manager ready. The integration uses the serial number as the login name.
4. For an EM420, you need an access token instead of the password. Create it in the web interface of the device under **Profile** > **Access tokens**, and authorize it there.

## Setup

[![Open your Home Assistant instance and start setting up a new integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=tq_energymanager)

1. Go to **Settings** > **Devices & services**.
2. Select **Add integration** and search for **TQ-Automation Energy Manager**.
3. Select your device: Energy Manager 100, 210, 300 or 420.
4. Enter the following information:
   - **Host**: The IP address or hostname of your Energy Manager. For example, `192.168.1.100`.
   - **Serial number**: The serial number of your Energy Manager. It is used as the login name.
   - **Password** (EM100, EM210 and EM300): The password of your Energy Manager.
   - **Access token** (EM420): The access token you created on the device.

Home Assistant can discover an EM300 or EM420 on your network using SSDP. Set up the other models by hand.
For a discovered device, you only need to enter the password, or the access token for an EM420.

### Changing the connection details

If the address, password or access token of your Energy Manager has changed, go to **Settings** > **Devices & services** > **TQ-Automation Energy Manager**, select the three dots menu next to the entry and select **Reconfigure**. Leave the password or access token empty to keep the current one.

The serial number cannot be changed. To use another Energy Manager, add it as a new device. If Home Assistant has discovered an EM420 with a different serial number under the new host, it refuses the change.

## Supported functionality

All entities belong to one device.

### Sensors

- **Purchase active power**
  - **Description**: The power you currently draw from the grid, in W.
- **Purchase active energy**
  - **Description**: The total energy you have drawn from the grid, in Wh.
  - **Remarks**: This sensor can be used in the Energy dashboard.
- **Feed-in active power**
  - **Description**: The power you currently feed into the grid, in W.
  - **Remarks**: Not available on an EM100.
- **Feed-in active energy**
  - **Description**: The total energy you have fed into the grid, in Wh.
  - **Remarks**: Not available on an EM100. This sensor can be used in the Energy dashboard.
- **Supply frequency**
  - **Description**: The frequency of the grid, in Hz.
  - **Remarks**: The device reports the frequency with an accuracy of three decimal places, for example 50.001 Hz. Home Assistant shows all three decimal places by default.

## Data updates

The integration polls data from the device every 60 seconds.

If you need newer data at certain times, let an automation call the `homeassistant.update_entity` action. One sensor is enough, because every update refreshes all sensors. This example updates every 5 seconds while another meter is unavailable:

```yaml
triggers:
  - trigger: time_pattern
    seconds: "/5"
conditions:
  - condition: state
    entity_id: sensor.my_other_meter
    state: unavailable
actions:
  - action: homeassistant.update_entity
    data:
      entity_id: sensor.energy_manager_420_purchase_active_power
mode: single
```

Requests less than 2 seconds apart are combined.

If the session on the device has expired, the integration logs in again and retries once. If the device cannot be reached, the entities become unavailable until the next successful update.

## Known limitations

- The integration only reads values from the device. It does not change any settings of your Energy Manager.
- The integration only provides the sensors listed above.

## Troubleshooting

<details>
<summary>Can't set up the device ("Failed to connect")</summary>

This means Home Assistant cannot reach the Energy Manager under the host you entered, or that the device sends no measurements.

1. Make sure your Energy Manager is powered on and connected to your network.
2. Check that the host is correct and that Home Assistant can reach the device on your network.
3. Check that the data interface of the device is not switched off.
4. Look for `tq_energymanager` in the Home Assistant log. It shows the reason.

</details>

<details>
<summary>Invalid authentication</summary>

This means the Energy Manager did not accept the serial number and password, or the access token.

1. Check that you entered the correct serial number and password. For an EM420, check that the access token is authorized and has not expired.
2. If you changed the password on the device, Home Assistant asks you to sign in again. Enter the new password to continue.

</details>

### Reporting a problem

Download the diagnostics and attach them to your [issue](https://github.com/stieler-it/ha-tq-energymanager/issues): go to **Settings** > **Devices & services** > **TQ-Automation Energy Manager**, select the three dots menu next to the entry and select **Download diagnostics**. The file contains the last measurements, but not your host, serial number, password or access token.

## Removing the integration

1. Go to **Settings** > **Devices & services** and select **TQ-Automation Energy Manager**.
2. Select the three dots menu next to the entry and select **Delete**.

If you installed it from the Marketplace, you can remove the integration files in the Marketplace afterwards.

## Development

The integration uses the [tqenergymanager](https://github.com/stieler-it/tqenergymanagerpy) library.

```bash
pip install -r requirements_test.txt
ruff check . && ruff format --check .
mypy
pytest
```

A release needs the same version in `custom_components/tq_energymanager/manifest.json` and in the tag of the GitHub release.

## Disclaimer

This project is not affiliated with TQ-Systems GmbH or any of its affiliates.
