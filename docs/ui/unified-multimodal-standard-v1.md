# U01 — Unified multimodal interaction contract v1.0

Status: proposed; implementation and qualification pending.

## Interaction
- One primary AI workspace and authorized conversation context; preserve specialized workspaces and security boundaries.
- One composer: Attach, Camera, Microphone, Send. Expose only supported capabilities; never show inert controls. During an active response, Send may become Stop response. Keep explicit session disconnect and mute controls accessible.
- One optional visualizer driven by actual runtime state, not synthetic capability claims. Keep transcript accessible.
- Camera preview and attachments appear in the conversation when selected. No camera or mic activation on page load. Explicit informed consent and permission before capture; clearly visible active indicators and immediate stop controls.
- Microphone has one capture owner per conversation; distinguish idle/requesting/listening/processing/speaking/error states. Text remains available during voice. Voice output uses existing approved provider and cinematic profile when supported. No paid fallback.
- Advanced settings: providers, voice preferences, device selection, diagnostics, graphics; reveal diagnostics when errors occur. Move specialized actions into contextual menus, preserving authorizations and approval dialogs.
- Do not share data, credentials or conversation history across products automatically.

## Design tokens
- 44 CSS px minimum touch targets, visible focus, accessible labels and status announcements, keyboard operability; no color-only status.
- Use existing theme infrastructure, semantic light/dark colors, spacing increments 4/8/12/16/24/32 px, radius 8/12/16 px; preserve engineering evidence palettes.
- 160–240 ms ordinary transitions; reduced-motion support. No additional runtime dependency for presentation.
- Responsive desktop and mobile layouts; avoid duplicate headers, modes, toolbars and nested navigation.

## Integration
- SPARK: reuse existing audio, camera consent, device orchestration and native bridge.
- VAOS: consolidate voice and multimodal controls without weakening founder authorization or operational governance.
- VYNDI OS: integrate only supported assistant capabilities; preserve ERP/MES, tenancy, SSO and approval authority.
- VEDM: preserve controlled engineering baseline, revision identity, evidence and release gates. If the repository is document-only, apply the interaction standard at its authorized viewer/integration boundary rather than adding an unauthorized capture service.

## Acceptance gates
1. Inventory existing routes, controls, ownership and supported capabilities; record feature parity and rollback baseline.
2. RED/GREEN tests for mic/camera consent, permission denial, repeated activation, stale acquisition cancellation, stream release on stop/sign-out, and single capture ownership.
3. Test text/voice continuity, interruption, attachment and camera provenance, provider failure and zero-cost quota exhaustion. Unsupported features remain absent or explicitly unavailable.
4. Verify keyboard, screen reader labels, reduced motion and responsive layouts at 360/768/1440 CSS px; verify actual browser behavior with permission mocks and separately qualify physical hardware.
5. Run native repository regression suite; no skipped security, authorization or engineering authority tests. No merge or deployment claims without evidence.
6. Preserve explicit approval for controlled actions; no automatic data migrations or external communications. Retire duplicate routes only after feature parity and compatibility redirect checks.

U01 is a design contract, not proof that multimodal capabilities exist or that any runtime implementation is complete.
