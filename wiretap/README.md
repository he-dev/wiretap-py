# wiretap-py

Wiretap adds structured activity metadata to standard Python logging.

```python

from wiretap import BASELINE, INTERNAL, Wiretap, story

# Initialize logger and Wiretap in one go.
logger, wiretap = Wiretap.get(__name__)


logger.info("Configuration loaded", extra=wiretap.snap("Configuration", story(INTERNAL)))

# Begin a new scope about "LoadWorkflow". 
with wiretap.begin_scope("LoadWorkflow", story(BASELINE), workflow_id=42) as about:
    # Required. Log the first event.
    logger.debug(None, extra=about.zero())
    
    # Optional. Log intermediate entries as ticks.
    logger.info("Working", extra=about.tick())
    
    # Required. Log the last event.
    logger.info("Loaded {properties[workflow_id]}", extra=about.last())
```

Use Wiretap's text or JSON formatter for message interpolation and structured output.
`BASELINE`, `INTERNAL`, `METADATA`, and `STRANGER` are built-in story names.
All four are available from `wiretap.data.activity_story`.
`BASELINE`, `INTERNAL`, and `METADATA` are also available from `wiretap`.
Use `story()` to set `activity.story` from a built-in or custom name.

`begin_scope`, `snap`, `zero`, `tick`, and `last` accept property mappings and
keyword properties. Later mappings override earlier ones, and keywords win.
Events inherit their scope's properties unless explicitly overridden.

An omitted LAST is emitted automatically through the wiretap's logger.
Lifecycle findings are emitted as `BEEP` events with a `properties.beep_code` code.
Invalid sequences use ERROR; remarks use DEBUG. Each enabled finding is emitted once per activity.
