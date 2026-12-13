"""Zero-dependency Model Context Protocol (MCP) server for EU Regulation (EU) 2023/1545 cosmetic 82-allergen compliance."""

from .server import (
    SERVER_NAME,
    SERVER_VERSION,
    handle_jsonrpc_message,
    main,
    run_self_test,
    run_stdio_server,
)
from .tools import (
    InciShieldMcpError,
    check_cosmetic_allergen_thresholds,
    expand_essential_oil_allergens,
    lookup_eu_allergen_2023_1545,
)

__version__ = SERVER_VERSION

__all__ = [
    "__version__",
    "SERVER_NAME",
    "SERVER_VERSION",
    "InciShieldMcpError",
    "check_cosmetic_allergen_thresholds",
    "expand_essential_oil_allergens",
    "lookup_eu_allergen_2023_1545",
    "handle_jsonrpc_message",
    "run_stdio_server",
    "run_self_test",
    "main",
]
