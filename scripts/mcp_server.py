import sys
import os

# Ensure the parent directory is in the path so we can import recall
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import recall

from mcp.server.fastmcp import FastMCP

# Initialize FastMCP server
mcp = FastMCP("Total Recall")

@mcp.tool()
def search_memory(query: str) -> str:
    """
    Search through the user's past conversation history using semantic search.
    Returns snippets of relevant past interactions.
    """
    # Capture the output of the existing search_history function
    from io import StringIO
    old_stdout = sys.stdout
    sys.stdout = mystdout = StringIO()
    
    try:
        mk = recall.get_master_key()
        recall.search_history(query, mk)
    finally:
        sys.stdout = old_stdout
        
    return mystdout.getvalue()

@mcp.tool()
def get_project_summary(limit: int = 10) -> str:
    """
    Retrieve the last few messages from the current project context.
    Useful for answering "where were we?" or "what was the last thing we did?".
    """
    from io import StringIO
    old_stdout = sys.stdout
    sys.stdout = mystdout = StringIO()
    
    try:
        mk = recall.get_master_key()
        recall.where_were_we(mk, limit=limit)
    finally:
        sys.stdout = old_stdout
        
    return mystdout.getvalue()

if __name__ == "__main__":
    mcp.run()
