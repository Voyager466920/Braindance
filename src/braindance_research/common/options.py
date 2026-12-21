"""Shared CLI flags. Callers choose the order and subset for each command."""


def engine(parser):
    parser.add_argument("--engine", choices=["local", "claude"], default="local")


def exchange(parser):
    parser.add_argument("--exchange", action="store_true")


def rounds(parser):
    parser.add_argument("--rounds", type=int, default=10)


def backend(parser):
    parser.add_argument("--backend", choices=["claude", "codex"], default="claude")
