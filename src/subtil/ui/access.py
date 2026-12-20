"""Interface ouverte au réseau local : qui peut entrer, et les chemins tels que les autres PC les voient.

Cas visé : la carte graphique est dans une autre machine (souvent une machine virtuelle), les films
sur un partage du réseau. Subtil tourne sur la machine qui a la carte ; on ouvre l'interface depuis
n'importe quel PC du réseau. Le chemin copié sur ce PC (\\\\nas\\films\\Film.mkv, Z:\\Film.mkv) n'est
pas celui que voit la machine de Subtil (/mnt/films/Film.mkv) : une correspondance les relie.
"""

import ipaddress
import os
import re
import socket
from pathlib import Path

PASSWORD_ENV = "SUBTIL_PASSWORD"
WINDOWS_PATH = re.compile(r"^(\\\\|//|[A-Za-z]:[\\/])")


def from_local_network(address: str | None) -> bool:
    """Machine du réseau local (privé, lien local, CGNAT de Tailscale) ou la machine elle-même.
    Une adresse publique n'entre pas, même avec le mot de passe : box mal réglée, redirection de port."""
    try:
        ip = ipaddress.ip_address((address or "").split("%")[0])
    except ValueError:
        return False
    if ip.version == 6 and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    return not ip.is_global and not ip.is_multicast and not ip.is_unspecified


def lan_address() -> str | None:
    """Adresse de cette machine sur le réseau local, à donner aux autres PC.
    Une socket UDP « connectée » choisit l'interface de sortie sans rien envoyer."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))
            address = s.getsockname()[0]
    except OSError:
        return None
    return None if address.startswith("127.") else address


def _normalize(path: str) -> str:
    return path.replace("\\", "/").rstrip("/")


def _unescape(field: str) -> str:
    """/proc/mounts écrit les espaces et caractères spéciaux en octal (\\040 pour une espace)."""
    return re.sub(r"\\([0-7]{3})", lambda m: chr(int(m.group(1), 8)), field)


def smb_mounts(mounts: Path = Path("/proc/mounts")) -> dict[str, str]:
    """Partages Windows montés sous Linux : //nas/films monté sur /mnt/films donne la correspondance
    \\\\nas\\films vers /mnt/films sans rien régler."""
    found: dict[str, str] = {}
    try:
        lines = mounts.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return found
    for line in lines:
        parts = line.split()
        if len(parts) >= 3 and parts[2] in ("cifs", "smb3", "smbfs") and parts[0].startswith("//"):
            found[_unescape(parts[0])] = _unescape(parts[1])
    return found


class PathMap:
    """Chemins vus depuis un autre PC, traduits en chemins de cette machine.
    Réglage : [interface.paths] "\\\\\\\\nas\\\\films" = "/mnt/films" ; les partages montés sous Linux
    sont reconnus d'eux-mêmes."""

    def __init__(self, configured: dict[str, str] | None = None, mounts: dict[str, str] | None = None):
        pairs = {**(smb_mounts() if mounts is None else mounts), **(configured or {})}
        # Le préfixe le plus long d'abord : \\nas\films\series avant \\nas\films.
        self.pairs = sorted(((_normalize(k), v) for k, v in pairs.items() if k and v),
                            key=lambda p: -len(p[0]))
        self.local_roots = sorted({v for v in pairs.values() if v})

    def to_local(self, raw: str) -> str:
        raw = raw.strip().strip('"')
        if not raw:
            return raw
        path = _normalize(raw)
        for prefix, local in self.pairs:
            # Windows ne distingue pas majuscules et minuscules : \\NAS\Films vaut \\nas\films.
            head, rest = path[:len(prefix)], path[len(prefix):]
            if head.casefold() == prefix.casefold() and rest[:1] in ("", "/"):
                rest = rest.strip("/")
                return str(Path(local, *rest.split("/"))) if rest else local
        return raw

    def unknown_hint(self, raw: str) -> str:
        """Pourquoi un chemin Windows n'existe pas ici, quand Subtil tourne sous Linux."""
        if os.name == "nt" or not WINDOWS_PATH.match(raw.strip()):
            return ""
        return (" (chemin vu depuis un PC Windows : Subtil tourne sur une machine Linux. Naviguer depuis "
                "la racine, ou relier ce chemin à celui de la machine dans subtil.toml, section [interface.paths])")
