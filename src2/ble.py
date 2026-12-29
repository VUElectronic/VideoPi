from bluezero import adapter, peripheral


# --------------------------------------------------
# BLE SERVER
# --------------------------------------------------

class BLE:
    def __init__(self, device_name, service_uuid, char_uuid, write_callback):
        adapters = list(adapter.Adapter.available())
        if not adapters:
            raise RuntimeError("No Bluetooth adapter found")

        self.adapter = adapters[0]
        if not self.adapter.powered:
            print("Powering Bluetooth adapter ON", flush=True)
            self.adapter.powered = True

        self.peripheral = peripheral.Peripheral(
            adapter_address=self.adapter.address,
            local_name=device_name,
            appearance=0,
        )
        self.peripheral.add_service(
            srv_id=1,
            uuid=service_uuid,
            primary=True,
        )
        self.peripheral.add_characteristic(
            srv_id=1,
            chr_id=1,
            uuid=char_uuid,
            value=[],
            notifying=False,
            flags=["write", "write-without-response"],
            write_callback=write_callback,
        )

    def publish(self):
        self.peripheral.publish()

    def stop(self):
        self.peripheral.mainloop.quit()

# --------------------------------------------------
# MAIN APPLICATION
# --------------------------------------------------

def main():

    from config import (DEVICE_NAME, SERVICE_UUID, COMMAND_UUID)
    
    def on_write(value, _options):
        try:

            command = bytes(value).decode(
                "utf-8"
            ).strip()

            if not command:
                raise ValueError("Empty command")

            print("Received: "+command)
            
        except (
            UnicodeDecodeError,
            ValueError,
            OSError,
            RuntimeError
        ) as error:

            print(
                f"BLE command rejected: {error}",
                flush=True
            )

    myble = BLE(DEVICE_NAME, SERVICE_UUID, COMMAND_UUID, on_write)
    myble.publish()


if __name__ == "__main__":
    main()
