"""Renderer that sends the six visual controls to TouchDesigner over OSC.

OSC is a small network protocol used by live audio/visual tools. Each
control goes out as its own message with one float in [0, 1]:

    /density 0.42
    /speed   0.80
    ...

In TouchDesigner an OSC In CHOP listening on the same port turns each
address into a channel (density, speed, ...).

Needs:  pip install python-osc
"""

from pythonosc.udp_client import SimpleUDPClient

from core import Renderer, VisualAction


class OSCRenderer(Renderer):

    def __init__(self, host: str = "127.0.0.1", port: int = 7000, prefix: str = ""):
        # host 127.0.0.1 = this computer; change it if TouchDesigner runs elsewhere.
        # prefix lets you namespace the addresses later, e.g. "/visual".
        self.client = SimpleUDPClient(host, port)
        self.prefix = prefix

    def send(self, action: VisualAction, t: float) -> None:
        for name, value in action.clipped().as_dict().items():
            self.client.send_message(f"{self.prefix}/{name}", float(value))
