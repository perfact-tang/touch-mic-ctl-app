# TouchMic 官网

Firebase Hosting 项目和站点都是 `touch-mic-ctl-app`。正式入口为 <https://touch-mic-ctl-app.web.app/>。根路径优先读取浏览器里保存的语言，其次使用浏览器首选语言，其他语言回退到英语。分享固定语言时使用 `/zh/`、`/ja/`、`/en/`。可加 `#downloads` 直达下载区。

## 本地预览

在项目根目录使用 Python 3.9+，无需安装 Python 第三方包。构建需准备好 `dist/` 下四个原始桌面安装包和同一版本的 SHA-256 清单。

```sh
python3 website/build.py
python3 -m http.server 8413 --bind 127.0.0.1 --directory website/build
```

- `content.py` 保存三语文案，`art.py` 绘制手机与图标。官网使用虚构的示例设备，不上传手机截图。
- `build.py` 中的 `VERSION` 与 `PLATFORMS` 指定版本和允许发布的文件。修改版本时同步检查系统需求、签名状态、安装步骤和三语文案。
- `website/build/` 是自动清理重建的输出目录。禁止将 Hosting 的 public 指向仓库根目录或 `dist/`。Android 预览包和原始清单中的 APK 条目不参与发布。
- Windows 离线安装包是 ZIP，含原始 .exe、三语离线说明和许可证。网页校验清单使用 ZIP 的摘要，压缩包内 README 提供 .exe 的摘要。

## 发布与核对

Firebase CLI 在发布前自动运行构建。先检查临时预览，再发布正式站。可将预览网址作为参数传给 `python3 website/verify.py`，不传参数会验证正式站。

```sh
firebase hosting:channel:deploy preflight --expires 1d --project touch-mic-ctl-app --no-authorized-domains
firebase deploy --only hosting --project touch-mic-ctl-app
python3 website/verify.py
```

验证程序下载页面、资源和四个桌面包，检查附件响应头、校验清单和安装文件内容，包括 Windows ZIP 解压后的 .exe。

## 封闭测试报名

分享 https://touch-mic-ctl-app.web.app/wishlist/ 或语言固定的 /zh/wishlist/、/ja/wishlist/、/en/wishlist/。仅接受愿意接收邀请的访客主动提交。网站不自动发邮件或同步 Play Console。

在 Firebase 控制台打开 Firestore 默认数据库的 wishlist 集合，按 status 等于 pending 过滤。查看 email、language 和 createdAt。先核对是否重复，再手动加入 Play 测试名单，单独发送邀请并把 status 改为 invited。此状态只标记已发信，参与人数以 Play Console 为准。收到删除请求时检查相同地址的所有记录。

公共客户端仅可新建符合 firestore.rules 的记录，不可查询或改动。使用随机文档 ID 避免通过邮箱探测已有报名。此简单表单不验证邮箱所有权，也不防止自动化重复提交。留意配额和异常增长。修改规则后单独运行 firebase deploy --only firestore:rules --project touch-mic-ctl-app。
