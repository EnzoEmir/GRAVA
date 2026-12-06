from dataclasses import dataclass, field


@dataclass
class ResultadoValidacao:
    erros: list[str] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)

    @property
    def valido(self) -> bool:
        return not self.erros

    def incorporar(self, outro: "ResultadoValidacao") -> None:
        self.erros.extend(outro.erros)
        self.avisos.extend(outro.avisos)
