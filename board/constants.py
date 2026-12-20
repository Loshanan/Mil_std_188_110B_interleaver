baudrate     = 115200
bitrate      = 150       # default value
intlsetting  = "short"   # default value
port         = "/dev/ttyUSB1"
idle_timeout = 3.0      # seconds of silence after the last byte before RX gives up
golden_dir   = "tb/vectors/golden"   # <golden_dir>/<bitrate>_<intl>/in.csv, out.csv (run from repo root)
log_dir      = "build/board_logs"    # <log_dir>/<intl>_<bitrate>.csv, written by rx.py, read by compare.py
