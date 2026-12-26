import datetime
import traceback

from openrgb import OpenRGBClient
from openrgb.utils import DeviceType
import time
from addons.color import Color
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

    def startup(self):
        """
        Starts the OpenRGB Client
        :return: The client
        """
        while True:
            try:
                client = OpenRGBClient()
                
                devices = Devices()
                if not client.devices:                          # empty list is falsy
                    # no hardware detected yet; raise a specific exception so
                    # the outer loop can retry without swallowing unrelated
                    # errors
                    raise NoDevicesFoundError("no devices found")
                else:
                    self.devices_by_id = {}
                    for device in client.devices:
                        device.set_mode(0)
                        color1 = colors[0].get_color()
                        color2 = colors[1].get_color()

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
        devices.set_gradient(device, gradient_min_steps, gradient_max_steps)

        if device_id == DeviceType.MOTHERBOARD:
            devices.set_color_final(device, colors[0].get_color(), 0)
        if device_id == DeviceType.DRAM:
            devices.set_volume(device, volume_level)
        devices.apply_final_layer(device)

    def main(self):
        self.color_selector()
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

    def color_selector(self):
        purple = Color()
        purple.set_hex("#5200b0")
        white = Color()
        white.set_hex("#ffffff")
        yellow = Color()
        yellow.set_hex("#ffff00")
        red = Color()
        red.set_hex("#ff0000")
        
        today = datetime.date.today()
        global colors
        if today.month in (11, 12):
            colors = [red, yellow]
        else:
            colors = [purple, white]

if __name__ == "__main__":
    volume = VolumeMonitor()
    volume.start()
    rgb = RGB(Settings.load())
    rgb.main()