# 低照度图像增强方法、装置、电子设备及存储介质

- 类型：技术交底书（invention_brief，合成示例）
- slug：low-light-image-enhancement
- 状态：frozen_for_drafting（已冻结）
- 版本：1
- 冻结日期：2026-12-01
- 语言：zh-CN

> 本示例为合成内容，仅用于演示字段、流程和校验，不指向任何真实论文、专利或未公开工作。SHA-256 哈希记录在 `invention_brief.json` 中，不写入本文件。

## 1. 方向与问题

- **方向**：面向低照度成像的噪声抑制与细节保持。
- **问题**：低照度图像信噪比低，暗区细节容易丢失；直接增强会放大噪声并造成色彩偏移。
- **应用场景**：夜间监控、车载视觉与移动终端成像。
- **约束**：不引入未公开模块名或内部项目名到联网检索；最终权利要求的布局由后续专利撰写阶段完成。

## 2. 检索范围与候选

| 项目 | 内容 |
|---|---|
| 会议 | CVPR、ICCV、ECCV、NeurIPS、ICLR、ICML |
| 期刊 | TPAMI、IJCV、TIP |
| 年份 | 方向近 3 年；基准/现有技术近 5–10 年 |
| arXiv | 纳入，单独标记 |
| 默认规模 | 摘要 20–30 篇；全文 4–8 篇；基准 1 篇；候选 2–3 个 |

检索式（CP1 已确认，均为公开化术语）：

1. `low-light image enhancement noise aware exposure`（web，2026-11-10，命中 14）
2. `low-light denoising detail preservation benchmark`（web，2026-11-10，命中 11）
3. `exposure-aware image enhancement`（arXiv 另标，2026-11-11，命中 8）

筛选结果：摘要 24 篇，全文 5 篇，基准 1 篇，候选设计 2 个。

候选池：

| ID | 标题 | 引用 | 年份 | 公开状态 | 决定 |
|---|---|---|---|---|---|
| P1 | Synthetic Baseline: Global Brightness Mapping | Example Authors, Synthetic Vision Conference, 2023 | 2023 | public（会议，2023-06-01） | 基准 |
| P2 | Synthetic Study of Exposure-Aware Denoising | Example Authors, Synthetic Vision Conference, 2024 | 2024 | public（会议，2024-06-01） | 纳入 |
| P3 | Synthetic Frequency-Domain Noise Decomposition | Example Authors, Synthetic Imaging Journal, 2024 | 2024 | public（期刊，2024-09-01） | 纳入 |
| P4 | Synthetic User Work on Low-Light Denoising | 用户自有论文（合成示例） | 2026 | under_review | 方法参考 |

基准 ID：P1。

## 3. 基准与局限

**基准**：P1，Synthetic Baseline: Global Brightness Mapping；Example Authors，Synthetic Vision Conference，2023；https://example.org/p1 。公开状态：public；公开事件：会议论文，2023-06-01，https://example.org/p1 。

局限：

- **L1**：全局亮度映射在暗区放大噪声。证据：E1。
- **L2**：缺少局部曝光估计，亮暗过渡区域容易产生色彩偏移。证据：E2。

## 4. 候选设计矩阵

### 候选 C1：局部曝光估计引导的噪声感知增强

- 对应基准局限：L1、L2。
- 借用机制：基于局部曝光估计的自适应增益与噪声方差约束；来源 E2。
- 集成方式：在增强增益前串联局部曝光估计分支，并以噪声方差约束限制暗区增益。
- 非简单拼接理由：曝光估计与增益约束共享同一噪声模型，后者的约束由前者输出的局部曝光图决定。
- 来源类别：new_combination；支撑：E1、E2。
- 验证：在合成低照度数据集上比较 PSNR 与暗区细节保持。
- 可行性：现有硬件可部署，推理开销可控。
- 依赖：局部曝光估计模型、噪声方差估计。
- 效果状态：待验证。
- 创新矩阵：表示（基线为全局亮度图，候选为局部曝光图，现有技术为逐像素伽马校正）；监督（基线无局部约束，候选使用噪声方差约束）；失败模式（基线暗区噪声放大，候选约束暗区增益）。

### 候选 C2：频域噪声分解与细节回注

- 对应基准局限：L1。
- 借用机制：频域噪声分解与细节回注；来源 E3。
- 集成方式：在增强后对高频残差做频域分解，将低频噪声与高频细节分开，再回注细节分量。
- 非简单拼接理由：噪声分解结果直接决定细节回注的权重，二者共用同一频带划分。
- 来源类别：new_combination；支撑：E2、E3。
- 验证：在合成低照度数据上比较暗区边缘保持与噪声水平。
- 可行性：需要频域变换，计算开销高于 C1。
- 依赖：频域变换、频带划分。
- 效果状态：待验证。
- 创新矩阵：表示（基线为全局亮度图，候选为频域残差，现有技术为小波去噪）；监督（基线无噪声分解，候选按频带约束）；失败模式（基线细节与噪声一起放大，候选需避免细节过平滑）。

## 5. 选定设计与模块

- **选定候选**：C1。
- **选型理由**：C1 同时处理 L1 与 L2，集成路径较短，所需依赖均在公开材料中有据；C2 的频域实现成本和不确定性更高。
- **可能的保护主题**：方法、装置、电子设备、存储介质。
- **说明**：本节只列简要发明点和保护主题，不写完整权利要求。

发明点：

- **IP1**：以局部曝光估计结果约束增强增益，并按噪声方差限制暗区放大。来源类别：new_combination；支撑：E1、E2；效果状态：预期。
- **IP2**：将用户确认的暗区标注筛选流程用于训练样本筛选。来源类别：user_unpublished；用户确认：是；证据：E4。
- **IP3**：在增强后加入局部对比度回注分支。来源类别：proposed；验证方法：在验证集上比较暗区边缘保持指标；效果状态：待验证。

模块：

- **M1** 局部曝光估计模块：估计局部曝光图；来源类别：paper_known；证据：E2。
- **M2** 噪声方差约束模块：按局部曝光图限制暗区增益；来源类别：new_combination；支撑：E1、E2；验证：与不加上限的基线比较暗区噪声。
- **M3** 暗区标注筛选模块：按用户确认的流程筛选训练样本；来源类别：user_unpublished；用户确认：是；证据：E4。
- **M4** 对比度回注模块：增强后回注局部对比度；来源类别：proposed；验证：对比消融。

## 6. 出处与证据

| ID | 类型 | 标题/引用 | 位置 | 短摘录 | 链接/DOI | 访问日期 | 公开状态 | 来源类别 |
|---|---|---|---|---|---|---|---|---|
| E1 | paper | Synthetic Baseline: Global Brightness Mapping；Example Authors, Synthetic Vision Conference, 2023 | §3.2 | "global brightness mapping amplifies dark-region noise" | https://example.org/p1 | 2026-11-12 | public | paper_known |
| E2 | paper | Synthetic Study of Exposure-Aware Denoising；Example Authors, Synthetic Vision Conference, 2024 | §4.1，式(2) | "local exposure constrains the gain in dark regions" | https://example.org/p2 | 2026-11-12 | public | paper_known |
| E3 | paper | Synthetic Frequency-Domain Noise Decomposition；Example Authors, Synthetic Imaging Journal, 2024 | §3.3 | "the high-frequency residual is decomposed by band" | https://example.org/p3 | 2026-11-13 | public | paper_known |
| E4 | paper | 用户提供的暗区标注流程（合成示例） | 用户内部记录（合成示例） | "用户确认的暗区标注与复核流程" | — | 2026-11-18 | not_public | user_unpublished（用户确认） |

## 7. 新组合与假设

**组合**：将局部曝光估计、噪声方差约束与用户确认的暗区标注筛选组合为一条增强流程。

- **H1**：局部曝光约束可降低暗区噪声放大。来源类别：new_combination；支撑：E1、E2；验证：合成数据集消融；效果状态：待验证。
- **H2**：暗区对比度回注可改善边缘保持。来源类别：proposed；验证：对比实验；效果状态：待验证。

## 8. 可行性、依赖与验证计划

- **可行性**：所需组件均有公开实现或用户材料支撑，可在现有 GPU 上验证。
- **依赖**：局部曝光估计模型、噪声方差估计、暗区标注流程。

验证计划：

- **V1**：暗区噪声抑制；方法：在同分辨率合成数据上比较 PSNR；效果状态：待验证。
- **V2**：用户标注一致性；方法：由第二标注者复核子集；效果状态：待验证。

技术效果：

- **EF1**：曝光感知去噪在合成数据集上降低暗区噪声。来源类别：paper_known；证据：E2；效果状态：已验证（仅指 E2 在其自身实验中的结果）。
- **EF2**：局部曝光估计与噪声方差约束组合后进一步降低暗区噪声放大。来源类别：new_combination；支撑：E1、E2；效果状态：预期。
- **EF3**：对比度回注改善边缘保持。来源类别：proposed；验证：对比实验；效果状态：待验证。

## 9. 现有技术与创造性风险

检索：Google Patents 与 CNIPA，2026-11-25。

检索式：

1. `low-light image enhancement noise`
2. `exposure-aware image enhancement patent`
3. `image denoising local exposure patent`

最接近的对比文件：

- **D1**：CN000000001A，基于全局亮度映射的图像增强方法；https://example.org/patent/1 ；相关性：同属低照度增强。
- **D2**：US0000000001A1，Noise-aware image enhancement；https://example.org/patent/2 ；相关性：噪声感知增强。
- **D3**：CN000000002A，局部曝光约束的图像增强方法；https://example.org/patent/3 ；相关性：局部曝光约束。

特征对比：

| 特征 | 本设计 | 对比文件 | 风险 |
|---|---|---|---|
| 局部曝光估计 | 有 | D2 公开曝光估计，但未与噪声方差联合约束 | 中 |
| 噪声方差约束 | 有 | D1、D3 未见该约束 | 中 |
| 暗区标注筛选 | 有（用户未公开） | 检索范围内未发现 | 低 |

结合动机/显而易见性：D2 已建议将曝光估计用于增益控制，D1/D3 未给出噪声方差约束与暗区标注筛选的结合动机；由于缺少联合约束，仍存在将已有模块组合起来的显而易见性风险。

风险等级：中。未回退 CP3（return_to_cp3=false）。检索局限：仅使用公开术语和两种数据库，语言/日期范围有限；正式检索由专利代理师完成。

## 10. 贡献归属与确认

贡献表：

| ID | 贡献项 | 来源 | 来源类别 | 归属 | 用户确认 |
|---|---|---|---|---|---|
| CO1 | 局部曝光估计引导的噪声感知增强设计 | paper | paper_known | 论文作者（示例） | 是 |
| CO2 | 暗区标注筛选流程 | user | user_unpublished | 用户（示例） | 是 |
| CO3 | 对比度回注分支的集成方案 | agent_proposed | proposed | 待确认 | 是（作为待验证项） |

用户自有论文：Synthetic User Work on Low-Light Denoising；公开状态：under_review（无公开事件）。

用户实质性贡献：存在；描述：用户确认了暗区标注筛选流程和暗区场景定义（合成示例）；已确认：是；确认日期：2026-11-28。

- **申请人**：示例申请人（合成示例）。
- **发明人**：示例发明人甲、示例发明人乙（均为人类；合成示例）。
- **权属**：示例申请人单位（合成示例；职务发明安排待正式确认）。

本设计自身公开状态：not_public；无公开事件。

确认记录：实质性贡献已确认；申请人/权属已确认；发明人已确认；自身公开状态已确认。

## 11. 待补充、开放问题与下一步

开放项：

- **O1**：完成暗区标注流程的完整录制；负责人：user；状态：open；影响后续撰写：是；影响章节：8、10。
- **O2**：确认对比度回注分支是否纳入独立权利要求；负责人：agent；状态：open；影响后续撰写：是；影响章节：5。

下一步：

1. 提交申请前由专利代理师完成正式检索并复核创造性风险。
2. 补充暗区标注流程的完整示例。
3. 由后续专利撰写阶段根据本交底书规划权利要求布局（本文件不包含完整权利要求）。
