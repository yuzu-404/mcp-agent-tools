from mcp.server.fastmcp import FastMCP

from src.server.tools.math_tool import calculate_expression
from src.server.tools.sql_tool import query_database
from src.server.tools.weather_tool import get_current_weather

mcp = FastMCP("Enterprise Operations")

mcp.tool()(query_database)
mcp.tool()(get_current_weather)
mcp.tool()(calculate_expression)

if __name__ == "__main__":
    mcp.run(transport="stdio")