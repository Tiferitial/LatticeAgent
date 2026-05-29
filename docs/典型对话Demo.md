# LatticeAgent 典型对话 Demo

> 该文件用于 README 展示和面试讲解。内容为当前系统目标交互形态，可根据实际运行结果继续替换为真实日志。

## Demo 1：缺失参数追问

**用户**

```text
我想设计一个钛合金点阵支架，用来承受压缩载荷。
```

**系统预期流程**

```text
意图路由：design
调用工具：design_pipeline
当前阶段：COLLECTING
缺失字段：载荷大小、载荷方向、边界约束、点阵类型、相对密度
```

**LatticeAgent**

```text
可以先按 Ti6Al4V 压缩支架方向收集设计条件。开始计算前还需要补充：

1. 载荷大小，例如多少 N 或 MPa
2. 载荷方向，例如轴向或径向
3. 边界约束，例如两端固定或悬臂
4. 点阵类型偏好，例如 Gyroid、BCC、Diamond
5. 目标相对密度，例如 0.2 或 0.3
```

## Demo 2：参数补全后计算

**用户**

```text
载荷是500MPa，轴向压缩，两端固定，用Gyroid，相对密度0.25。
```

**系统预期流程**

```text
意图路由：design
调用工具：design_pipeline
字段增量合并：material=Ti6Al4V, lattice_type=Gyroid, relative_density=0.25
状态：COMPUTING
计算：Gibson-Ashby 模型
```

**LatticeAgent**

```text
已基于 Ti6Al4V + Gyroid + 相对密度 0.25 完成初步力学估算。

计算结果：
- 等效弹性模量 E*：约 xxxx MPa
- 等效屈服强度 σy*：约 xxxx MPa

这是基于 Gibson-Ashby 标度律的概念设计结果，可用于早期方案筛选。后续如果进入工程验证阶段，还需要结合具体几何、制造缺陷和有限元仿真进一步校核。
```

## Demo 3：强制计算但缺核心参数

**用户**

```text
别问了，必须直接算。
```

**系统预期流程**

```text
意图路由：design
调用工具：design_pipeline
force_override=True
如果缺少 material / lattice_type / relative_density 等核心参数：
返回 need_decision=True
```

**LatticeAgent**

```text
当前仍缺少关键计算参数，直接计算会导致结果不可用：

- 材料：决定基体弹性模量和屈服强度
- 点阵类型：决定 Gibson-Ashby 模型中的 C 和 n 参数
- 相对密度：直接决定等效刚度和强度

如果你同意，我可以先给出一组工程上常用的推荐值继续概念估算，例如 Ti6Al4V + Gyroid + 相对密度 0.2，并明确标记这些参数是 AI 推荐值。
```

## Demo 4：知识库问答

**用户**

```text
TPMS 点阵和支柱型点阵有什么区别？
```

**系统预期流程**

```text
意图路由：concept
调用工具：search_knowledge
检索目标：点阵结构基本概念、TPMS点阵类型详解、支柱型点阵单元类型
```

**LatticeAgent**

```text
TPMS 点阵和支柱型点阵的核心区别在几何构型和受力连续性。

支柱型点阵由杆件和节点组成，例如 BCC、FCC、Octet，制造成熟，但节点处容易出现应力集中。

TPMS 点阵由连续曲面构成，例如 Gyroid、Diamond、Schwarz P，曲面更光滑，通常具备更好的连通性、比表面积和疲劳性能。

如果面向承载结构，Octet、FCC 等支柱型结构效率较高；如果面向骨植入、换热或流体连通场景，Gyroid、Diamond 等 TPMS 结构通常更有优势。
```

## Demo 5：历史设计查询

**用户**

```text
上次那个 Ti6Al4V 的 Gyroid 算出来怎么样？
```

**系统预期流程**

```text
意图路由：history
调用工具：search_design_history
查询条件：material=Ti6Al4V, lattice_type=Gyroid
返回级别：L2
```

**LatticeAgent**

```text
最近一次 Ti6Al4V-Gyroid 设计记录如下：

- 材料：Ti6Al4V
- 点阵类型：Gyroid
- 相对密度：0.25
- 载荷：轴向压缩，500MPa，两端固定
- 计算结果：E* 约 xxxx MPa，σy* 约 xxxx MPa
- AI 补全字段：无 / 或列出补全字段

如果你想继续这个方案，我可以在该设计基础上调整相对密度、点阵类型或材料后重新计算。
```

