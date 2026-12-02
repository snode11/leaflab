# Flowers 最终测试案例素材接入

接入状态：待实现。当前工作区缺少最终测试原图和逐图预测文件；页面保留缺失提示，接手者取得并核验素材后再接入。

## 当前可用数据

`GET /api/teaching-cases` 与 `/api/teaching-cases/export` 从两个固定来源生成记录：

- `outputs/preservation/flowers102_final_test_56274021_20261017/retained/test/run/canonical.json`：各比较、各种子的修正与退步图像 ID。
- 同一 `retained/` 下的 `admission/run/scoring-labels.json`：图像 ID 与数据集参考类别。

记录身份是 `contrast:seed:image_id`，例如 `b-a:17:4`。当前接口只提供参考类别及两方案是否匹配参考，`image_status` 为 `not_attached`。这些信息不能还原错误预测类别或 102 类分数。

范围固定为 6,149 张官方测试照片、种子 17 / 29 / 43、102 个零起始类别。四种比较为 B−A、C−A、C−B、C−D；A/B/C/D 分别为 ordinary / view_matched / relative / disrupted。验证集案例是另一组证据，不能替代这里的测试记录。

## 所需原始素材

[最终测试方法说明](research/FLOWERS102_FINAL_TEST_METHODS.md)记录的原研究机器归档位置如下；该路径在当前工作区不可用，其他机器上的现存状态尚未核实：

```text
/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/
  outputs/preservation/flowers102_final_test_56274021_20261017/
```

需要其中的 `retained/test/run/predictions/seal.json`、seal 引用的逐图预测文件、对应图像清单及来源校验记录。实际字段与文件名以归档自身的 schema 和清单为准。

文档记录的校验信息：

| 素材 | 字节数 | SHA-256 |
| --- | ---: | --- |
| 完整结果压缩归档 | 252,039,073 | `6eb8428c457ad2704c6a40bd5d3ad1f599c478ffd05a1b67e29bfdb4d94fddcd` |
| 原始照片包 `102flowers.tgz` | 344,862,509 | `2d01ecc807db462958cfe3d92f57a8c252b4abd240eb955770201e45f783b246` |
| 最终测试 prediction seal | 以归档清单为准 | `82687151f628918348ce3a3496176c7888dfdc368da5742f04e5d117f7e01937` |

完整结果归档记录为 124 个 payload 文件，共 598,973,649 字节；其压缩包包含清单在内共 125 个成员。它不包含重复的公共照片包。测试预测应包含 73,788 行，即 6,149 张照片 × 12 个方案/种子组合；不要把同归档中的 validation parity 预测混入测试展示。

当前 GitHub 演示 Release 的 76 文件素材包不包含这份完整预测归档或完整照片包。读取已保存的预测不需要重新训练、推理或下载权重。

## 代码入口

| 文件 | 接入涉及的部分 |
| --- | --- |
| [teaching_cases.py](../src/leaflab/studies/teaching_cases.py) | `project_pairs`、来源校验、分页与完整导出；现有 `SOURCES` 保存两份摘要的精确指纹 |
| [server.py](../src/leaflab/app/server.py) | `/api/teaching-cases` 路由与本地鉴权；当前没有此组测试照片的图片端点 |
| [teaching-records.ts](../apps/contact/src/demo-experience/teaching-records.ts) | 行类型、分页/导出校验、关联案例投影；目前严格要求 `not_attached` 和两个固定来源 |
| [TeachingCases.tsx](../apps/contact/src/demo-experience/TeachingCases.tsx) | 案例详情、图片缺失提示、两方案结果 |
| [TeachingRelatedCase.tsx](../apps/contact/src/demo-experience/TeachingRelatedCase.tsx) | 同一照片跨比较的详情与证据缺失提示 |
| [TeachingComparison.tsx](../apps/contact/src/demo-experience/TeachingComparison.tsx) | 比较页关于照片未附上的说明 |
| [TeachingExport.tsx](../apps/contact/src/demo-experience/TeachingExport.tsx) | 导出字段及数据范围 |

## 接入约束与验证

- 按图像 ID、种子、方案及 checkpoint SHA 联结，不能只靠文件排序或类别名称。十二个 checkpoint 的指纹在最终测试方法说明中。
- 照片字节须与已核验包/图像清单一致；不能用相似照片、验证集照片或重新编码的替代品冒充原始输入。
- 预测应保持原始 102 类顺序，核对有限数值、概率和、argmax、两分支融合及参考匹配关系。显示为原始模型分数，不称为校准置信度。
- 单项缺失或校验失败时保留明确的缺失状态；照片恢复不代表预测分数也已恢复。既有统计、来源指纹和全部案例范围保持真实对应。
- 图片只能通过受限、鉴权、校验过的端点读取，不能开放任意文件路径。原图、完整预测归档及模型保持在 Git 外。
- 当前前端分页读取上限为 256 KiB，完整导出为 2 MiB。增加向量后需要核算响应大小；单例详情按需加载是可选实现方式，尚未实现。

相关验证入口：后端 [test_teaching_cases.py](../tests/leaflab/test_teaching_cases.py)，前端 `teaching-comparison.test.tsx`、`teaching-related.test.tsx`、`claim-teaching.test.tsx` 及导航/焦点测试。接入后需要覆盖错误 ID、种子/方案错配、坏指纹、缺失素材、分页/导出一致性，以及图片与分数实际显示。
