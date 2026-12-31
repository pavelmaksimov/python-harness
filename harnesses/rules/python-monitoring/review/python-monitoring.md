---
description: MUST USE for reviewing Prometheus initialization, labels, and integration ownership.
id: python-monitoring
reviewer: code
---

# Python monitoring adapter review — review criteria

The design contract — responsibilities, boundaries, code shapes — is the
context rule `.cursor/rules/python-monitoring/python-monitoring.mdc`. Read it before checking;
this file owns only the criteria.

## Review criteria

- [ ] The selected llm_common package is used; unrelated PyPI pycommons is not installed or imported.
- [ ] Metrics initialize once at process start and skip tests/local; build_prometheus_metrics receives only dev, preprod, or prod.
- [ ] Metric names use the package prefix and label values remain bounded; inbound HTTP resources use route templates.
- [ ] FastAPI uses the provided middleware and scrape endpoint; Flask instrumentation is added only when the application already uses Flask.
- [ ] Tracked actions use the required suffix and do not swallow exceptions inside the tracked block.
- [ ] Telegram monitoring uses the provided transport and places action tracking inside processing_errors.
- [ ] Instrumented base-client sessions are not wrapped a second time; resource paths remove IDs and required monitoring names are set.
- [ ] Optional SQLAlchemy and LLM metrics are added only when the corresponding integrations exist.
