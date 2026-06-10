# candidate-store Delta Specification

## REMOVED Requirements

### Requirement: 对话存储

**Reason**: 对话存储职责转移到 SessionStore (memory.jsonl)。CandidateStore 专注简历/JD/评分的 Mock 数据源。

**Migration**: `CandidateStore._conversations`、`send_message()`、`get_conversation()`、`record_outbound()`、`_generate_reply()`、`_append_msg()` 方法移除。`send_message` 工具不再写 CandidateStore。
