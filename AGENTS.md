# Mental Rental local Python phase

- Work from the [review](phase-0/README.md) and one behavior per ticket. Preserve the workbook and stable IDs. Version changes to experimental rules.
- Keep gameplay in typed Python under src/mental_rental. Use pure legal queries, isolated staged state, explicit failures and deterministic ordering. Policies may see public inputs and their own cards only.
- Limit functions to 60 physical lines including comments and blanks after formatting. Avoid direct and indirect recursion. Review the call graph.
- Run the [local checks](README.md). Add direct examples for each supported side and reject unsupported inclusions. Report tests, changed behavior and unresolved decisions.
- Use separate worktrees for concurrent tickets once a Git checkout exists. Coordinate shared interfaces and review rule changes with Will and Eddy.
