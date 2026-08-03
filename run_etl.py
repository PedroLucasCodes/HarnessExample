#!/usr/bin/env python
"""Atalho para executar a rotina como script comum: ``python run_etl.py --records 5000``.

Este arquivo existe apenas para colocar a raiz do projeto no ``sys.path`` — o que ele
ganha por estar na raiz. A rotina, as flags e a orquestração continuam em
``src/pipeline.py`` (A5).
"""

from src.pipeline import main

if __name__ == "__main__":
    raise SystemExit(main())
