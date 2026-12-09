"""Utilitário comum das linhas de comando de bench/."""
from __future__ import annotations

import os
import sys


def run_cli(main) -> None:
    """Executa main() e encerra com o código devolvido.

    Se a saída for um pipe fechado antes do fim (ex.: "... | head"), encerra sem
    traceback, como recomenda a documentação do Python sobre SIGPIPE.
    """
    try:
        code = main()
        sys.stdout.flush()
    except BrokenPipeError:
        devnull = os.open(os.devnull, os.O_WRONLY)
        os.dup2(devnull, sys.stdout.fileno())
        code = 1
    sys.exit(code)
