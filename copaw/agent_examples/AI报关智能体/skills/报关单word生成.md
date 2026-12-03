---
name: declaration_docx_render
description: >-
  调用麟鲤 HTTP API 生成报关草单 Word。
---

# 报关草单 Word 生成

把符合下文形状的 **草单 JSON** 交给后端，生成 **`.docx`**；第二步用返回的 **`downloadUrl`** **GET** 下载。

## 公共约定

### HTTP

| Header | 值 |
|--------|-----|
| `Content-Type` | `application/json` |
| `Accept` | `application/json` |

演示环境常无鉴权；生产可能有 Bearer，以部署方为准。

### 下载第二步

成功响应里的 **`downloadUrl`**（或 **`url`**，二者相同）指向预览地址，本质是：

```http
GET http://14.103.213.69:5173/{downloadUrl}
```

若 `downloadUrl` 已是 `https://…` 完整地址，直接 GET；若以 **`/api/files/`** 开头，则 **`GET http://14.103.213.69:5173/ + downloadUrl`**。

文件名固定为 **`declaration.docx`**；路径里的第一段目录为 **`adhoc-<uuid>`**（无事件接口）或 **`eventId`**（事件接口）。

---

## API

### `POST http://14.103.213.69:5173/api/declaration-docx/render`

#### 请求体：两种范式（二选一）

**范式甲 — 中文键**

根对象必填：

- **`declarationType`**：字符串 **`IMPORT`** 或 **`EXPORT`**（大小写不敏感）。
- **`表头`**：对象，键见下文「进口表头中文键全集」「出口表头中文键全集」。嵌套规则见「嵌套字段形状」。
- **`商品明细`**（可选）：数组；省略视为 **`[]`**。

若 **同时**误传了 **`declarationHeaderJson`**（camelCase），服务端 **只认中文 `表头`**。

**范式乙 — camelCase 扁平（无中文 `表头` 时使用）**

- **`declarationType`**：同上。
- **`declarationHeaderJson`**：对象，键为英文 camelCase，见下文「进口表头 camelCase」「出口表头 camelCase」。也可传等价 JSON 字符串。
- **`commodityItemsJson`**（可选）：数组；省略视为 **`[]`**。每行字段见「商品明细 camelCase 行结构」。

---

### 嵌套字段形状（仅范式甲）

| 用途 | JSON 形状 |
|------|-----------|
| 境内收货人 / 境内发货人 / 消费使用单位 / 生产销售单位 | `{ "统一社会信用代码": "…", "名称": "…" }`，两键都要有，空则 `""` |
| 进境关别、出境关别、运输方式、监管方式、征免性质、启运港、贸易国(地区)、启运国(地区)、经停港、入境口岸、指运港、离境口岸、包装种类、成交方式、运抵国(地区) 等 | `{ "代码": "…", "名称": "…" }`，两键都要有，空则 `""` |

---

### 进口 · 表头中文键全集（范式甲）

以下键 **`表头`** 对象均应出现（值可为空字符串或合法嵌套对象 / 数字）：

`境内收货人`，`进境关别`，`进口日期`，`申报日期`，`备案号`，`境外发货人`，`运输方式`，`运输工具名称`，`航次号`，`提运单号`，`货物存放地点`，`消费使用单位`，`监管方式`，`征免性质`，`许可证号`，`启运港`，`合同协议号`，`贸易国(地区)`，`启运国(地区)`，`经停港`，`入境口岸`，`包装种类`，`件数`，`毛重(千克)`，`净重(千克)`，`成交方式`，`运费`，`保费`，`杂费`，`随附单证及编号`，`标记唛码及备注`。

其中 **`件数`、`毛重(千克)`、`净重(千克)`** 在 Schema 中为数字；也可用字符串，服务端会规范化。

---

### 出口 · 表头中文键全集（范式甲）

`境内发货人`，`出境关别`，`出口日期`，`申报日期`，`备案号`，`境外收货人`，`运输方式`，`运输工具名称及航次号`，`提运单号`，`生产销售单位`，`监管方式`，`征免性质`，`许可证号`，`合同协议号`，`贸易国(地区)`，`运抵国(地区)`，`指运港`，`离境口岸`，`包装种类`，`件数`，`毛重(千克)`，`净重(千克)`，`成交方式`，`运费`，`保费`，`杂费`，`随附单证及编号`，`标记唛码及备注`。

---

### 商品明细 · 中文键（范式甲）

每行对象必填键（值可为空字符串或数字等）：

**进口**：`项号`，`商品编号`，`商品名称`，`规格型号`，`数量及单位`（字符串数组），`单价`，`总价`，`币制`，`原产国(地区)`，`最终目的国(地区)`，**`境内目的地`**，`征免`。

**出口**：同上，但最后地域字段为 **`境内货源地`**（勿写「境内目的地」）。

---

### 进口 · 表头 camelCase（范式乙 · declarationHeaderJson）

扁平字符串键（值均为字符串或数字写进 JSON 后由服务端转字符串）：  
`domesticCreditCode`，`domesticNameCn`，`entryCustoms`，`entryCustomsName`，`importDate`，`declareDate`，`recordNo`，`overseasNameEn`，`trafMode`，`trafModeName`，`transportName`，`voyageNo`，`billNo`，`goodsPlace`，`producerCreditCode`，`producerNameCn`，`tradeMode`，`tradeModeName`，`cutMode`，`cutModeName`，`licenseNo`，`loadingPort`，`loadingPortName`，`contractNo`，`tradeArea`，`tradeAreaName`，`originCountry`，`originCountryName`，`transitPort`，`transitPortName`，`entryPort`，`entryPortName`，`wrapType`，`wrapTypeName`，`packNo`，`grossWt`，`netWt`，`transMode`，`transModeName`，`freight`，`insurance`，`otherFee`，`attachedDocs`，`noteS`。

---

### 出口 · 表头 camelCase（范式乙）

`domesticCreditCode`，`domesticNameCn`，`exportCustoms`，`exportCustomsName`，`exportDate`，`declareDate`，`recordNo`，`overseasNameEn`，`trafMode`，`trafModeName`，`transportName`，`billNo`，`producerCreditCode`，`producerNameCn`，`tradeMode`，`tradeModeName`，`cutMode`，`cutModeName`，`licenseNo`，`contractNo`，`tradeArea`，`tradeAreaName`，`destCountry`，`destCountryName`，`destPort`，`destPortName`，`exitPort`，`exitPortName`，`wrapType`，`wrapTypeName`，`packNo`，`grossWt`，`netWt`，`transMode`，`transModeName`，`freight`，`insurance`，`otherFee`，`attachedDocs`，`noteS`。

---

### 商品明细 camelCase（范式乙 · commodityItemsJson 数组元素）

每行对象常用键：`itemNo`，`commodityCode`，`commodityName`，`specModel`，`qtyAndUnit`，`unitPrice`，`totalPrice`，`currency`，`originCountry`，`finalDestCountry`，`domesticPlace`，`taxExemption`。  
（进口出口共用 **`domesticPlace`** 存「境内目的地」或「境内货源地」文案。）

---

### 范式甲 · 最小示例（进口 · 结构示意）

```json
{
  "declarationType": "IMPORT",
  "表头": {
    "境内收货人": { "统一社会信用代码": "91xxxxxxxxxxxxxx", "名称": "某公司" },
    "进境关别": { "代码": "2233", "名称": "浦东机场" },
    "进口日期": "20260204",
    "申报日期": "20260205",
    "备案号": "",
    "境外发货人": "OVERSEAS NAME",
    "运输方式": { "代码": "5", "名称": "航空运输" },
    "运输工具名称": "",
    "航次号": "",
    "提运单号": "",
    "货物存放地点": "",
    "消费使用单位": { "统一社会信用代码": "", "名称": "" },
    "监管方式": { "代码": "0110", "名称": "一般贸易" },
    "征免性质": { "代码": "101", "名称": "一般征税" },
    "许可证号": "",
    "启运港": { "代码": "", "名称": "" },
    "合同协议号": "",
    "贸易国(地区)": { "代码": "JPN", "名称": "日本" },
    "启运国(地区)": { "代码": "JPN", "名称": "日本" },
    "经停港": { "代码": "", "名称": "" },
    "入境口岸": { "代码": "", "名称": "" },
    "包装种类": { "代码": "99", "名称": "其他包装" },
    "件数": 1,
    "毛重(千克)": 100,
    "净重(千克)": 90,
    "成交方式": { "代码": "1", "名称": "CIF" },
    "运费": "",
    "保费": "",
    "杂费": "",
    "随附单证及编号": "",
    "标记唛码及备注": ""
  },
  "商品明细": [
    {
      "项号": 1,
      "商品编号": "1234567890",
      "商品名称": "品名",
      "规格型号": "",
      "数量及单位": ["10千克"],
      "单价": 1,
      "总价": 10,
      "币制": "人民币",
      "原产国(地区)": "中国(CHN)",
      "最终目的国(地区)": "中国(CHN)",
      "境内目的地": "(31222)上海某区",
      "征免": "照章征税(1)"
    }
  ]
}
```

---

### 成功响应（HTTP 200）

```json
{
  "downloadUrl": "/api/files/adhoc-xxxxxxxx/declaration.docx",
  "url": "/api/files/adhoc-xxxxxxxx/declaration.docx",
  "fileName": "declaration.docx",
  "objectKey": "adhoc-xxxxxxxx/declaration.docx",
  "storagePrefix": "adhoc-xxxxxxxx"
}
```

### 错误

| HTTP | 说明 |
|------|------|
| **400** | 参数错误（缺 `declarationType`，或既无 `表头` 也无 `declarationHeaderJson` 等） |
| **501** | 服务端缺少对应进出口 Word 模板 |
| **500** | 生成或存储失败 |

---

## 使用步骤

1. 准备好 **`declarationType`** 与草单（范式甲或乙）。
2. **`POST /api/declaration-docx/render`**，Body 使用上文约定。
3. 读取响应 **`downloadUrl`**，**GET** 下载 **`declaration.docx`**。
4. HTTP 客户端读超时建议 **≥ 60 秒**。

---

## 禁止事项

- 不要假设存在本文件以外的「契约文档」路径；**字段以本节清单为准**。
