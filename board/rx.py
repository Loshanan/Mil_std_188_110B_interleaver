import argparse
import os
from UART import UART
import constants

def out_file_name(intl, bitrate):
   return f"{constants.log_dir}/bd_{intl}_{bitrate}.csv"     # compare.py reads this same name

def run_rx(uart, intl, bitrate, stop_event=None, expected_bytes=None):
   os.makedirs(constants.log_dir, exist_ok=True)             # build/board_logs/ on a fresh clone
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
