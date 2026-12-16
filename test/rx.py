import argparse
from UART import UART
import constants

def out_file_name(intl, bitrate):
   return f"../tb/board_logs/bd_{intl}_{bitrate}.csv"

def run_rx(uart, intl, bitrate, stop_event=None, expected_bytes=None):
   return uart.receive(out_file_name(intl, bitrate), stop_event, expected_bytes,
                       idle_timeout=constants.idle_timeout)

def main():
   ap = argparse.ArgumentParser()
   ap.add_argument("--port", default=constants.port)
   ap.add_argument("--baud", type=int, default=constants.baudrate)
   ap.add_argument("--bitrate", type=int, default=constants.bitrate)
   ap.add_argument("--intl", default=constants.intlsetting)
   args = ap.parse_args()

   with UART(port=args.port, baudrate=args.baud) as uart:
       try:
           run_rx(uart, args.intl, args.bitrate)
       except KeyboardInterrupt:
           pass

if __name__ == "__main__":
   main()

