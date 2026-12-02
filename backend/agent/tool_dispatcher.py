from backend.agent.tools import TOOL_FUNCTIONS


# ============================================================
# Dispatch Tool
# ============================================================

def dispatch_tool(tool_name, arguments):

    print(f"\nTool requested: {tool_name}")
    print(f"Tool arguments: {arguments}")

    # --------------------------------------------------------
    # Check whether tool exists
    # --------------------------------------------------------

    if tool_name not in TOOL_FUNCTIONS:

        return {
            "success": False,
            "error": f"Unknown tool: {tool_name}"
        }

    # --------------------------------------------------------
    # Get tool
    # --------------------------------------------------------

    tool_function = TOOL_FUNCTIONS[tool_name]

    # --------------------------------------------------------
    # Execute tool
    # --------------------------------------------------------

    try:

        result = tool_function(arguments)

        print(f"Tool result: {result}")

        return result

    except Exception as error:

        return {
            "success": False,
            "error": str(error)
        }