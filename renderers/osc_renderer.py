"""Sends the visual controls to TouchDesigner over OSC, one float message per control.

    /density 0.42
    /speed   0.80

An OSC In CHOP on the same port turns each address into a channel.
Requires python-osc.
"""

from pythonosc.udp_client import SimpleUDPClient

from core import Renderer, VisualAction


class OSCRenderer(Renderer):

    def __init__(self, host: str = "127.0.0.1", port: int = 7000, prefix: str = ""):
        # change host if TouchDesigner runs on another machine; prefix namespaces
        # the addresses, e.g. "/visual"
        self.client = SimpleUDPClient(host, port)
        self.prefix = prefix

    def send(self, action: VisualAction, t: float) -> None:
        for name, value in action.clipped().as_dict().items():
            self.client.send_message(f"{self.prefix}/{name}", float(value))
