# Storm 关键提示词 (Prompts)

Storm 使用 Stanford 的 **DSPy** 框架，其 Prompt 不是传统的字符串模板，而是定义在 `dspy.Signature` 的 DocString 中。DSPy 运行时会自动将这些 Signature 编译成发给 LLM 的最终 Prompt。

以下是三个核心阶段的 Prompt 定义：

## 1. 生成大纲草稿 (Draft Outline)

**源码位置**: `knowledge_storm/storm_wiki/modules/outline_generation.py` -> `WritePageOutline`

这个阶段仅依赖 LLM 的内部知识（Parametric Knowledge）生成基础大纲。

```python
"""
Write an outline for a Wikipedia page.
Here is the format of your writing:
1. Use "#" Title" to indicate section title, "##" Title" to indicate subsection title, "###" Title" to indicate subsubsection title, and so on.
2. Do not include other information.
3. Do not include topic name itself in the outline.
"""
```

**输入参数**:
*   `topic`: The topic you want to write. (prefix: *"The topic you want to write: "*)

**输出参数**:
*   `outline`: (prefix: *"Write the Wikipedia page outline:\n"*)

---

## 2. 生成修正后的大纲 (Refined Outline)

**源码位置**: `knowledge_storm/storm_wiki/modules/outline_generation.py` -> `WritePageOutlineFromConv`

这个阶段结合了预写作阶段收集到的对话历史 (`conv`)，要求 LLM 基于新信息完善草稿大纲。

```python
"""
Improve an outline for a Wikipedia page. You already have a draft outline that covers the general information. Now you want to improve it based on the information learned from an information-seeking conversation to make it more informative.
Here is the format of your writing:
1. Use "#" Title" to indicate section title, "##" Title" to indicate subsection title, "###" Title" to indicate subsubsection title, and so on.
2. Do not include other information.
3. Do not include topic name itself in the outline.
"""
```

**输入参数**:
*   `topic`: The topic you want to write. (prefix: *"The topic you want to write: "*)
*   `conv`: Conversation history (包含 Wikipedia Writer 和 Topic Expert 的多轮问答). (prefix: *"Conversation history:\n"*)
*   `old_outline`: 上一步生成的草稿大纲. (prefix: *"Current outline:\n"*)

**输出参数**:
*   `outline`: (prefix: *'Write the Wikipedia page outline (Use "#" Title" to indicate section title, "##" Title" to indicate subsection title, ...):\n'*)

---

## 3. 根据大纲生成报告章节 (Report/Article Generation)

**源码位置**: `knowledge_storm/storm_wiki/modules/article_generation.py` -> `WriteSection`

这个 Prompt 负责基于检索到的具体信息片段 (`info`) 撰写具体的章节内容，并强制要求使用内联引用。

```python
"""
Write a Wikipedia section based on the collected information.

Here is the format of your writing:
    1. Use "#" Title" to indicate section title, "##" Title" to indicate subsection title, "###" Title" to indicate subsubsection title, and so on.
    2. Use [1], [2], ..., [n] in line (for example, "The capital of the United States is Washington, D.C.[1][3]."). You DO NOT need to include a References or Sources section to list the sources at the end.
"""
```

**输入参数**:
*   `info`: The collected information (包含了带有索引的 Snippets). (prefix: *"The collected information:\n"*)
*   `topic`: The topic of the page. (prefix: *"The topic of the page: "*)
*   `section`: The section you need to write. (prefix: *"The section you need to write: "*)

**输出参数**:
*   `output`: (prefix: *"Write the section with proper inline citations (Start your writing with # section title. Don't include the page title or try to write other sections):\n"*)
