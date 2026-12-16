import argparse
import threading

import constants
from UART import UART
from tx import load_bytestream, run_tx
from rx import run_rx

def main():
   ap = argparse.ArgumentParser()
   ap.add_argument("mode", choices=["tx", "rx", "both"])
   ap.add_argument("--port", default=constants.port)
   ap.add_argument("--baud", type=int, default=constants.baudrate)
   ap.add_argument("--bitrate", type=int, default=constants.bitrate)
   ap.add_argument("--intl", default=constants.intlsetting)
   args = ap.parse_args()

   do_tx = args.mode in ("tx", "both")
   do_rx = args.mode in ("rx", "both")
   bytestream = load_bytestream(args.intl, args.bitrate) if do_tx else None

   with UART(port=args.port, baudrate=args.baud) as uart:
       stop = threading.Event()
       rx_thread = None

       if do_rx:
           expected = len(bytestream) if bytestream else None
           rx_thread = threading.Thread(
               target=run_rx,
               args=(uart, args.intl, args.bitrate, stop, expected))
           rx_thread.start()          # start RX first so no bytes are missed

       try:
           if do_tx:
               run_tx(uart, bytestream)
           if rx_thread:
               rx_thread.join()
       except KeyboardInterrupt:
           print("\nStopping...")
           stop.set()
           if rx_thread:
               rx_thread.join()

if __name__ == "__main__":
   main()

