## Spider with GRPC

----

#### Please submit issue if you have any question or advice.

You can find all GRPC API from [proto file](protocol%2Fspider.proto).

----

#### Now this server support:

| function                              | support | note                                                                  |
|---------------------------------------|---------|-----------------------------------------------------------------------|
| Bing wallpapaer                       | ☑️      | Support both url and redirect type with both Chinese main land and US |
| Upload wallpaper to Tencent COS daily | ☑️      | You should setup your own Tencent Cloud config                        |
| Weibo Hot                             | ☑️      |                                                                       |
| Zhihu Hot                             | ☑️      |                                                                       |
| 36氪出海热榜                          | ☑️      | 最新文章，按页面顺序返回标题、链接及序号；沿用 D36KrHot 接口             |
| Wall Street News                      | ☑️      |                                                                       |
| ODaily News                           | ☑️      |                                                                       |
| CaiXin News                           | ☑️      |                                                                       |
| Latest Gold Price                     | ☑️      |                                                                       |
| Currency Exchange rate                | ☑️      |                                                                       |

微博热搜的突发爆点提醒可选启用，具体的事件规则、环境变量、持久化与上线核验见[微博突发爆点提醒运维说明](docs/weibo-breaking-alerts.md)。

知乎热榜支持服务器自动续期。设置 `ZHIHU_AUTH` 为专用账号的初始 `z_c0`，
设置 `ZHIHU_AUTO_REFRESH=true` 启用；未启用时仍直接使用环境变量。
`ZHIHU_AUTH_STATE_PATH` 默认 `/data/zhihu-auth/session.json`，其目录必须挂载持久卷。
文件权限为600，目录为700；凭据文件不得提交Git或输出到日志。

服务启动及每6小时检查一次，首次建立续期状态，此后只在到期前7天续期。
流程为获取refresh token、签名并编码请求交换新Cookie、验证热榜、原子保存。
爬虫读取保存后的Cookie，无需重启；Pod重建也会读取该状态。
失败时保留原Cookie，至少6小时后重试，并记录不含凭据的警告日志。
需要验证码或重新登录时仍需人工处理；此流程使用非公开接口，不能保证永久有效。
以后更换账号或手动换token，更新Deployment的 `ZHIHU_AUTH` 并滚动更新即可，
新初始token会隔离旧缓存。可设置 `ZHIHU_AUTO_REFRESH=false` 退回手动模式。




