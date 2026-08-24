"""Control and exception engine. Empty until Prompt 1.

Contract for anything added here:

  - Decorated with @control(id, title, severity, cfo_explanation) from fincon.registry.
  - Returns an exception set: the rows that failed, plus the SQL that found them.
  - Every threshold it uses comes from fincon.config, never a literal in this file.
  - The cfo_explanation is plain English and is what gets read aloud in the room.
  - Detection logic is derived from accounting logic and statistical properties only.
    Nothing here has ever seen a label.
"""

from __future__ import annotations
