# Utter workflow examples

This repository is for examples of [Utter](https://github.com/AIpRoBuilder/Utter)
workflows. It does not contain any examples yet.

## Set up Utter

You need Git, Python 3.10 or newer, and an MCP-capable coding agent. On macOS or
Linux, install Utter in a virtual environment:

```bash
git clone https://github.com/AIpRoBuilder/Utter.git
cd Utter
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
```

In your agent's MCP configuration, register Utter using absolute paths:

```json
{
  "mcpServers": {
    "utter": {
      "command": "/absolute/path/to/Utter/.venv/bin/utter-mcp",
      "env": {
        "UTTER_DEFAULT_WORKSPACE": "/absolute/path/to/utter-workspace"
      }
    }
  }
}
```

Replace both paths with your own and restart the agent. The workspace is where
Utter stores workflows. For other installation options, see the
[Utter quick start](https://github.com/AIpRoBuilder/Utter#quickstart).

## Copy and run an example

Once examples are available, clone this repository and choose an example. For a
complete Utter workflow directory, copy the **whole directory** into the
workspace configured above, preserving its workflow ID (directory name):

```bash
git clone https://github.com/AIpRoBuilder/utter_workflows.git
mkdir -p /absolute/path/to/utter-workspace/workflows
cp -R /path/to/utter_workflows/WORKFLOW_ID /absolute/path/to/utter-workspace/workflows/
```

Replace the paths and `WORKFLOW_ID` with the selected example's actual directory
and name. Do not copy over an existing workflow; choose a fresh workspace if the
ID is already in use. Follow any example-specific setup instructions, including
credentials for external services.

In your MCP-connected agent, ask it to list workflows, verify and describe
`WORKFLOW_ID`, start its service, and run a step using the described input
format. If the workflow asks for input, respond through the agent to continue
the same session. For details, see
[Utter's run instructions](https://github.com/AIpRoBuilder/Utter#run-interact-and-evolve).
Utter runs workflow code locally without an OS sandbox, so review examples
before running them. Do not edit Utter-owned workflow files after copying; use
Utter to evolve them.
