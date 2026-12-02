"""Base de los agentes. Un agente sin implementación real lo dice (no se simulan capacidades)."""
from .roles import ROLES

class SinImplementar(Exception):
    pass

class Agente:
    clave = None                      # una de ROLES
    def __init__(self, bd):
        self.bd = bd
        self.numero, self.departamento, self.nombre, self.funcion = ROLES[self.clave]
    def log(self, msg, proyecto=None, nivel="info"):
        self.bd.log(self.nombre, msg, proyecto, nivel)
    def ejecutar(self, proyecto, paso, datos):
        """Hace su trabajo y devuelve un dict con lo producido (se guarda en los datos del proyecto)."""
        raise SinImplementar(f"{self.nombre}: el paso {paso} aún no está implementado")

def crear_agentes(bd, implementaciones=None):
    """Un objeto por rol. `implementaciones` = {clave: clase} sustituye los que ya funcionan de verdad."""
    implementaciones = implementaciones or {}
    agentes = {}
    for clave in ROLES:
        cls = implementaciones.get(clave) or type(f"Agente_{clave}", (Agente,), {"clave": clave})
        agentes[clave] = cls(bd)
    return agentes
