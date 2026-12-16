import serial
import time

class UART:
    def __init__(self, port="/dev/ttyUSB1", baudrate=115200, timeout=1):
        self.port = port
        self.baudrate = baudrate
        self.bytesize = serial.EIGHTBITS
        self.parity = serial.PARITY_NONE
        self.stopbits = serial.STOPBITS_ONE
        self.timeout = timeout

        self.ser = serial.Serial(
            port=self.port,
            baudrate=self.baudrate,
            bytesize=self.bytesize,
            parity=self.parity,
            stopbits=self.stopbits,
            timeout=self.timeout,
        )

    def send(self, message, chunk_size=16, delay=0.01):
        '''
            expecting message as array of binary strings
            chunk_size: bytes written per burst
            delay: seconds to wait between bursts
        '''
        data = bytes(int(m, 2) for m in message)
        print(f"Sending {len(data)} bytes")
        for i in range(0, len(data), chunk_size):
            self.ser.write(data[i:i + chunk_size])
            self.ser.flush()          # block until the chunk has left the OS buffer
            time.sleep(delay)

    def receive(self, file_name, stop_event=None, expected_bytes=None, idle_timeout=None, extra_wait=0.5):
        '''
            Writes received bytes to file_name. Stops when:
              - stop_event is set, or
              - expected_bytes have arrived, or
              - idle_timeout seconds pass with no data after the first byte
            Returns number of bytes received.
        '''
        count = 0
        last_rx = time.monotonic()
        done_at = None                  # when expected_bytes was reached
        with open(file_name, "w") as f:
            f.write("data\n")
            while not (stop_event and stop_event.is_set()):
                chunk = self.ser.read(self.ser.in_waiting or 1)
                if chunk:
                    last_rx = time.monotonic()
                    for b in chunk:
                        f.write("\n".join(f"{b:08b}"[::-1]) + "\n")
                        # print(f"Received: {b:08b}")
                    count += len(chunk)
                    f.flush()
                    if expected_bytes is not None and count >= expected_bytes and done_at is None:
                        done_at = time.monotonic()
                elif idle_timeout and count > 0 and time.monotonic() - last_rx > idle_timeout:
                    break

                # grace period over: stop listening
                if done_at is not None and time.monotonic() - done_at > extra_wait:
                    break

        self.rx_count = count
        self.rx_extra = max(0, count - expected_bytes) if expected_bytes is not None else 0

        if expected_bytes is not None:
            if count > expected_bytes:
               print(f"WARNING: received {self.rx_extra} extra byte(s) "
                     f"({count} vs {expected_bytes} expected)")
            elif count < expected_bytes:
               print(f"WARNING: received {expected_bytes - count} fewer byte(s) "
                     f"({count} vs {expected_bytes} expected)")
            else:
               print(f"Received exactly {count} bytes")

        return count
 
    def close(self):
        if self.ser.is_open:
            self.ser.close()
            print("Serial device closed!")
 
    def __enter__(self):
        return self
 
    def __exit__(self, *exc):
        self.close()
 
