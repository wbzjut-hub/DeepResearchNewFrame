# Researcher Role (研究员)

Researcher 是负责信息搜集、分析和总结的核心执行角色。

## 架构升级 v2.0

为提高研究深度并避免"做表面功夫"，Researcher 的执行流程已被重构为严格的 **4 步流水线 (4-Step Pipeline)**：

### 1. Analyze (需求分析)
*   **Action**: `AnalyzeQueriesAction`
*   **逻辑**: 智能判断启动模式。
    *   **Cold Start (冷启动)**: 无前置信息。基于 Query 生成广度优先搜索词。
    *   **Hot Start (热启动)**: 检测到 `context` (已有知识) 或 `rationale` (拒稿理由/补充指令)。执行 **Gap Analysis (差异分析)**，仅针对缺失信息生成搜索词，严禁重复搜索。

### 2. Search (执行搜索)
*   **Action**: `SearchAction`
*   **逻辑**: 批量执行生成的搜索词，调用 `tvly_search` 工具，并对结果进行 URL 去重。

### 3. Summarize (总结归纳)
*   **Action**: `SummarizeAction`
*   **逻辑**: 专注于信息整合。将零散的搜索片段整合成一篇连贯的、针对 Query 的回答。此步骤不进行质量评价。

### 4. Review & Split (审查与裂变)
*   **Action**: `ReviewAndSplitAction`
*   **逻辑**: **[全自动]** 扮演 "Critical Research Director" (严苛的研究总监)。
    *   **Auto-Review**: LLM 自我评估总结质量。
    *   **Rationale Passing**: 如果评估不通过，生成 `rationale` (拒稿理由)。这个 Rationale 会作为最高优先级指令传递给子任务。
    *   **Dynamic Recursion**: 自动触发图扩展，生成子任务来专门修补被指出的缺陷。

## 输入输出

*   **Input**: `query`, `step_id`, `(Optional) context`, `(Optional) rationale`
*   **Output**: `search_answer` (最终总结), `(Optional) steps` (动态生成的子任务)
