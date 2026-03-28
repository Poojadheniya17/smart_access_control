"""
utils/gate_signal.py — Physical gate output interface.

Abstracts the gate hardware signal so the rest of the system
never knows whether it's running on a Raspberry Pi, a relay board,
a webhook, or in simulation mode.

Configure via .env:
    GATE_MODE=simulate    (default — logs signal, no hardware)
    GATE_MODE=gpio        (Raspberry Pi GPIO pin)
    GATE_MODE=serial      (RS-232 relay board)
    GATE_MODE=webhook     (HTTP POST to gate controller)

Usage:
    from utils.gate_signal import GateController
    gate = GateController()
    gate.open("MH12AB1234")   # opens gate for this plate
    gate.status()             # returns current gate state
"""

import logging
import os
import time
import threading
from datetime import datetime

logger = logging.getLogger(__name__)

GATE_MODE         = os.getenv("GATE_MODE", "simulate")
GATE_OPEN_SECONDS = int(os.getenv("GATE_OPEN_SECONDS", "5"))   # how long gate stays open
GATE_GPIO_PIN     = int(os.getenv("GATE_GPIO_PIN", "18"))       # BCM pin on Raspberry Pi
GATE_SERIAL_PORT  = os.getenv("GATE_SERIAL_PORT", "COM3")       # Windows: COM3, Linux: /dev/ttyUSB0
GATE_WEBHOOK_URL  = os.getenv("GATE_WEBHOOK_URL", "")           # e.g. http://gate-unit/open


class GateController:
    """
    Unified gate controller. Instantiate once and reuse.
    Thread-safe — multiple detections can trigger open() concurrently.
    """

    def __init__(self):
        self._state = "CLOSED"
        self._lock  = threading.Lock()
        self._mode  = GATE_MODE.lower()
        self._timer = None

        if self._mode == "gpio":
            self._init_gpio()
        elif self._mode == "serial":
            self._init_serial()

        logger.info("GateController initialised — mode=%s open_duration=%ds",
                    self._mode, GATE_OPEN_SECONDS)

    # ── Public interface ──────────────────────────────────────────────────────

    def open(self, plate: str = "") -> bool:
        """
        Send open signal to the gate hardware.
        Gate auto-closes after GATE_OPEN_SECONDS.
        Returns True if signal sent successfully.
        """
        with self._lock:
            if self._state == "OPEN":
                logger.debug("Gate already open — ignoring duplicate open() for %s", plate)
                return True

            try:
                self._send_open_signal()
                self._state = "OPEN"
                logger.info("GATE OPEN ← %s (will close in %ds)", plate or "unknown", GATE_OPEN_SECONDS)

                # Auto-close timer
                if self._timer:
                    self._timer.cancel()
                self._timer = threading.Timer(GATE_OPEN_SECONDS, self._auto_close)
                self._timer.daemon = True
                self._timer.start()
                return True

            except Exception as exc:
                logger.error("Gate open signal failed: %s", exc)
                return False

    def close(self) -> bool:
        """Manually close the gate before the auto-close timer fires."""
        with self._lock:
            try:
                self._send_close_signal()
                self._state = "CLOSED"
                if self._timer:
                    self._timer.cancel()
                logger.info("GATE CLOSED (manual)")
                return True
            except Exception as exc:
                logger.error("Gate close signal failed: %s", exc)
                return False

    def status(self) -> dict:
        return {
            "state": self._state,
            "mode":  self._mode,
            "auto_close_seconds": GATE_OPEN_SECONDS,
            "timestamp": datetime.utcnow().isoformat(),
        }

    # ── Signal implementations ────────────────────────────────────────────────

    def _send_open_signal(self):
        if self._mode == "simulate":
            logger.info("[SIMULATE] Gate open signal sent")

        elif self._mode == "gpio":
            import RPi.GPIO as GPIO
            GPIO.output(GATE_GPIO_PIN, GPIO.HIGH)

        elif self._mode == "serial":
            self._serial_conn.write(b"OPEN\r\n")
            self._serial_conn.flush()

        elif self._mode == "webhook":
            import urllib.request, json
            data = json.dumps({"action": "open"}).encode()
            req = urllib.request.Request(
                GATE_WEBHOOK_URL, data=data,
                headers={"Content-Type": "application/json"},
                method="POST"
            )
            urllib.request.urlopen(req, timeout=3)

        else:
            raise ValueError(f"Unknown GATE_MODE: {self._mode}")

    def _send_close_signal(self):
        if self._mode == "simulate":
            logger.info("[SIMULATE] Gate close signal sent")

        elif self._mode == "gpio":
            import RPi.GPIO as GPIO
            GPIO.output(GATE_GPIO_PIN, GPIO.LOW)

        elif self._mode == "serial":
            self._serial_conn.write(b"CLOSE\r\n")
            self._serial_conn.flush()

        elif self._mode == "webhook":
            import urllib.request, json
            data = json.dumps({"action": "close"}).encode()
            req = urllib.request.Request(
                GATE_WEBHOOK_URL, data=data,
                headers={"Content-Type": "application/json"},
                method="POST"
            )
            urllib.request.urlopen(req, timeout=3)

    def _auto_close(self):
        with self._lock:
            self._send_close_signal()
            self._state = "CLOSED"
            logger.info("GATE CLOSED (auto-timer)")

    # ── Hardware init ─────────────────────────────────────────────────────────

    def _init_gpio(self):
        try:
            import RPi.GPIO as GPIO
            GPIO.setmode(GPIO.BCM)
            GPIO.setup(GATE_GPIO_PIN, GPIO.OUT, initial=GPIO.LOW)
            logger.info("GPIO initialised — BCM pin %d", GATE_GPIO_PIN)
        except ImportError:
            logger.warning("RPi.GPIO not available — falling back to simulate mode")
            self._mode = "simulate"

    def _init_serial(self):
        try:
            import serial
            self._serial_conn = serial.Serial(
                GATE_SERIAL_PORT, baudrate=9600, timeout=1
            )
            logger.info("Serial port opened: %s", GATE_SERIAL_PORT)
        except Exception as exc:
            logger.warning("Serial port failed (%s) — falling back to simulate mode", exc)
            self._mode = "simulate"

    def __del__(self):
        if self._mode == "gpio":
            try:
                import RPi.GPIO as GPIO
                GPIO.cleanup()
            except Exception:
                pass
        elif self._mode == "serial":
            try:
                self._serial_conn.close()
            except Exception:
                pass


# ── Singleton for use across the app ─────────────────────────────────────────
_gate_instance: GateController | None = None

def get_gate() -> GateController:
    """Return the shared GateController instance (lazy init)."""
    global _gate_instance
    if _gate_instance is None:
        _gate_instance = GateController()
    return _gate_instance
