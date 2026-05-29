from fastapi import APIRouter, Depends

from ..deps import get_current_user
from ..models import User

router = APIRouter(prefix="/api/devices", tags=["devices"])


@router.get("/serial")
def serial_ports(_: User = Depends(get_current_user)):
    try:
        from serial.tools import list_ports
        ports = [
            {
                "device": port.device,
                "description": port.description,
                "hwid": port.hwid,
            }
            for port in list_ports.comports()
        ]
        return {"items": ports}
    except Exception as exc:
        return {"items": [], "error": str(exc)}


@router.get("/audio")
def audio_devices(_: User = Depends(get_current_user)):
    try:
        import sounddevice as sd
        devices = sd.query_devices()
        items = []
        for idx, device in enumerate(devices):
            items.append(
                {
                    "id": idx,
                    "name": device.get("name"),
                    "max_input_channels": device.get("max_input_channels"),
                    "max_output_channels": device.get("max_output_channels"),
                    "default_samplerate": device.get("default_samplerate"),
                }
            )
        return {"items": items}
    except Exception as exc:
        return {"items": [], "error": str(exc)}
