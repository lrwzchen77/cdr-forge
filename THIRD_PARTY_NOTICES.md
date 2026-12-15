# 第三方材料与许可记录

本仓库新增的原创代码及相关文档采用木兰宽松许可证第 2 版（MulanPSL-2.0），完整条款见 [LICENSE](LICENSE)。第三方材料按各自许可证或使用条款处理，不因收录到本仓库而变更许可。

使用第三方代码、讲义、图片、数据、模型或其他材料时，在下表逐项登记。直接分发的材料需保留原有版权、许可证及免责声明；只提供外部链接时注明获取和使用条件。无法确认共享权限的材料先提供合法来源入口，不复制上传。

| 材料／组件名称 | 类型与版本 | 官方来源链接 | 许可证／使用条款 | 使用方式及仓库位置 | 应保留的声明／引用 |
| --- | --- | --- | --- | --- | --- |
| BoltzGen（沐曦适配环境） | 软件 v0.2.0 | https://github.com/MetaX-MACA/metax-ai4s （LifeScience 入口；C550 预装 `/opt/conda`） | 按其仓库许可证使用；本仓库不重新分发源码 | 在 C550 上调用 `boltzgen` 完成抗体设计流程；`scripts/*.sh`、`results/` | 保留原项目名称与仓库链接 |
| Boltz-2 | 模型/软件 v2.2.0 | https://huggingface.co/boltzgen/boltzgen-1 （权重经 hf-mirror 下载） | 按其模型卡/使用条款；本仓库不重新分发权重 | 由 BoltzGen 调用进行 folding 与 affinity 预测；仅记录命令与结果 | 注明模型来源与版本 |
| PD-L1 结构 `7UXQ` | 结构数据（PDB ID 7UXQ, chain A） | https://www.rcsb.org/structure/7UXQ （下载：`https://files.rcsb.org/download/7UXQ.cif`） | RCSB PDB / wwPDB 数据使用条款（CC0 1.0） | 作为设计抗原；`scripts/setup.sh` 下载，不随仓库分发结构文件 | 引用 PDB ID 7UXQ 与 RCSB 来源 |
| Fab 骨架配置 | BoltzGen 官方示例（adalimumab 6cr1、necitumumab 6b3s） | 沐曦镜像 `/opt/boltzgen/example/fab_scaffolds/` | 随 BoltzGen 仓库许可证；本仓库不重新分发原文件 | 设计抗体可变区骨架（引用路径与参数） | 注明来自 BoltzGen 官方示例 |

补充依赖文件（如 `requirements.txt`、`pyproject.toml` 或锁文件）时记录实际版本；本表重点注明直接引入、修改或再分发的第三方内容，以及数据和模型的特殊使用条件。表中无条目时仍须检查实际使用的材料，不能据此推断其可自由分发。
