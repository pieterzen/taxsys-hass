# Taxsys Home Assistant Integration

A professional custom component for Home Assistant to track taxi rides from the Taxsys portal.

## 🚀 Features
- **Live Tracking**: Real-time taxi location on the HASS map via `device_tracker`.
- **Smart Scheduling**: Next departure time and driver name sensors.
- **Ride History**: Tracks the previous ride's departure, arrival, and total duration.
- **Localized**: Full support for Dutch (NL) and English (EN).
- **Efficient**: Built with `DataUpdateCoordinator` and `aiohttp` for non-blocking, high-performance updates.

## 🛠 Installation

### Manual Installation
1. Copy the `taxsys` folder into your Home Assistant `/config/custom_components/` directory.
2. Restart Home Assistant.
3. Go to **Settings** $\rightarrow$ **Devices & Services** $\rightarrow$ **Add Integration** $\rightarrow$ Search for **"Taxsys"**.
4. Enter your credentials and company code.

### Requirements
- Home Assistant 2023.1+
- `aiohttp`
- `beautifulsoup4`

## ⚙️ Configuration
The integration requires:
- **Company Code**: (e.g., `g-wda`)
- **Username**: Your portal login email.
- **Password**: Your portal password.
- **Language**: `en` or `nl`.
