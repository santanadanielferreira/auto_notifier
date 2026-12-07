---
tipo: guia
atualizado: 2026-12-07
---

# Contrato para Novos Módulos (`BaseCheckModule`)

Adicionar um novo site monitorado exige apenas criar um arquivo Python em `backend/app/modules/<nome_do_modulo>.py` herdando de `BaseCheckModule`. O `ModuleRegistry` descobre o módulo automaticamente na inicialização e o Angular passa a exibir os campos sem alteração de front-end.

## Checklist de Implementação
1. Definir `ConfigModel(BaseModel)` com `Field(title=..., description=...)` e tipos padrão (`str`, `int`, `float`, `bool`, `date`, `Literal[...]`). Para campos sensíveis, usar `json_schema_extra={"format": "password"}`.
2. Definir `StateModel(BaseModel)` para guardar o melhor estado já notificado e evitar alertas duplicados.
3. Definir `manifest = ModuleManifest(slug=..., name=..., description=..., category=..., execution_mode=ExecutionMode.HTTP | ExecutionMode.BROWSER, default_interval_minutes=..., requires_auth_session=...)`.
4. Implementar `async def check(self, config, last_state, context) -> CheckResult`.
5. Se o site exigir login ou apresentar CAPTCHA/verificação humana, retornar `CheckStatus.ACTION_REQUIRED` imediatamente sem tentar contornar a proteção.
