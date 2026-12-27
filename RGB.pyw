import traceback

from openrgb import OpenRGBClient
from openrgb.utils import DeviceType
import time
from addons.color_scheme import ColorScheme
from addons.devices import Devices
from addons.settings import Settings
from addons.volume import VolumeMonitor 

class NoDevicesFoundError(RuntimeError):
    """Raised when the OpenRGBClient reports no hardware devices."""
    pass

color_2_percentage = 0.2

class RGB():
    def __init__(self, settings=None):
        self.client = None
        self.devices = None
        self.devices_by_id = {}
        self.settings = settings if settings is not None else Settings()
        self.color_scheme = ColorScheme(self.settings)

    def startup(self):
        """
        Starts the OpenRGB Client
        :return: The client
        """
        while True:
            try:
                client = OpenRGBClient()
                
                devices = Devices(settings=self.settings)
                if not client.devices:                          # empty list is falsy
                    # no hardware detected yet; raise a specific exception so
                    # the outer loop can retry without swallowing unrelated
                    # errors
                    raise NoDevicesFoundError("no devices found")
                else:
                    self.devices_by_id = {}
                    color1, color2 = self.color_scheme.get_palette()
                    for device in client.devices:
                        device.set_mode(0)

                        devices.add_device(device, color1, color2, color_2_percentage)
                        device_id = device.type
                        self.devices_by_id.setdefault(device_id, []).append(device)
                        for zone_index, zone in enumerate(device.zones):
                            hue_correction = self.settings.get_hue_correction(
                                getattr(device, "name", ""),
                                getattr(zone, "name", ""),
                            )
                            if hue_correction:
                                devices.set_color_correction(
                                    device,
                                    zone_index=zone_index,
                                    hue_correction=hue_correction,
                                    color_index=2,
                                )
                    return client,devices
            except Exception:
                traceback.print_exc()
                time.sleep(1)

    def update_effects(self, device, devices, volume_level, device_id) -> None:
        gradient_min_steps, gradient_max_steps = self.settings.gradient_steps
        primary_color = self.color_scheme.get_palette()[0]
        devices.effect_manager.run_effects(
            device,
            {
                "gradient_min_steps": gradient_min_steps,
                "gradient_max_steps": gradient_max_steps,
                "volume_level": volume_level,
                "primary_color": primary_color,
                "final_position": 0 if device_id == DeviceType.MOTHERBOARD else None,
            },
        )

    def main(self):
        client, devices = self.startup()

        while True:
            try:
                start = time.perf_counter()
                volume.update_volume()
                volume_level = volume.get_volume()

                for device_id, grouped_devices in self.devices_by_id.items():
                    for device in grouped_devices:
                        self.update_effects(device, devices, volume_level, device_id)
                client.show()

                elapsed = time.perf_counter() - start
                sleep_time = 1.0 / self.settings.fps - elapsed
                
                if sleep_time > 0:
                    time.sleep(sleep_time)
            except Exception:
                traceback.print_exc()
                client, devices = self.startup()

if __name__ == "__main__":
    volume = VolumeMonitor()
    volume.start()
    rgb = RGB(Settings.load())
    rgb.main()