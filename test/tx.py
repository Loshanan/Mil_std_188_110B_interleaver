import argparse
from UART import UART
import constants

def load_bytestream(intl, bitrate):
   in_file_name = f"../tb/sim_stim/{intl}_{bitrate}/in_{intl}_{bitrate}.csv"
   with open(in_file_name) as f:
       f.readline()            # discard first line
       data = [line.split(",")[0].strip() for line in f if line.strip()]
   return [("").join(data[i:i+8][::-1]) for i in range(0, len(data), 8)]

def run_tx(uart, bytestream):
   uart.send(bytestream)

def main():
   ap = argparse.ArgumentParser()
   ap.add_argument("--port", default=constants.port)
   ap.add_argument("--baud", type=int, default=constants.baudrate)
   ap.add_argument("--bitrate", type=int, default=constants.bitrate)
   ap.add_argument("--intl", default=constants.intlsetting)
   args = ap.parse_args()

   with UART(port=args.port, baudrate=args.baud) as uart:
       run_tx(uart, load_bytestream(args.intl, args.bitrate))

if __name__ == "__main__":
   main()

