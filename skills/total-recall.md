# Total Recall

You have the "Total Recall" skill, which allows you to retrieve and search through the user's past conversation history across different sessions and projects.

## When to use this skill
- When the user asks "Where were we?", "What was the last thing we did?", or similar questions about recent context.
- When the user mentions a past project, bug, or solution and asks if you remember it (e.g., "Remember how we fixed that auth bug?").
- When you need more context about a topic that isn't in the current session but might be in the user's long-term memory.

## How to use this skill
- **For recent context:** Use the `total-recall_get_project_summary` tool to retrieve the last few interactions from the current project.
- **For semantic search:** Use the `total-recall_search_memory` tool with a descriptive query to find relevant snippets from any past conversation.

Always try to integrate the retrieved memory naturally into your response, explaining that you've looked into the user's conversation history to find the answer.
