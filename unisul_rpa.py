"""Inicializador do Unisul RPA para os atalhos do Windows e do Linux."""

import sys

if __name__ == "__main__" and sys.argv[1:] == ["--robot-login"]:
    from unisul.robot.painel import iniciar

    sys.exit(iniciar(True))

from unisul.studio.editor import Editor, EXEMPLO, criar_app, main

__all__ = ["Editor", "EXEMPLO", "criar_app", "main"]

if __name__ == "__main__":
    main()
