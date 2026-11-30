# 部署交接 · learn.yaolib.cc

评估报告的线上地址：`https://learn.yaolib.cc/teaching/eval/`

## 完整接入链路

```
用户浏览器
  ↓ https://learn.yaolib.cc/teaching/eval/case-XXX.html
Cloudflare Tunnel（域名在 Cloudflare 侧指向 Tunnel，服务器端无需改 DNS）
  ↓ cloudflared-learn.service（systemd 托管，重启自启）
http://127.0.0.1:8787
  ↓ learning_workbench.py（手动起，重启后需手动拉起）
~/.hermes/teaching/eval/ 静态目录（HTML 放这里即可上线）
```

## 部署命令（生成 → 上线）

```bash
cd ~/work/pmo-qe-20261126

# 单个 case 报告页
/tmp/finalenv/bin/python build_view.py
cp view_L0-PLN-001-C001.html ~/.hermes/teaching/eval/case-L0-PLN-001-C001.html

# 汇总页
/tmp/finalenv/bin/python _collect_summary.py
/tmp/finalenv/bin/python build_summary.py
cp summary.html ~/.hermes/teaching/eval/summary.html
```

## 关键组件清单

| 组件 | 位置 | 管理方式 | 重启后 |
|---|---|---|---|
| Cloudflare Tunnel | `~/.cloudflared/config.yml` | systemd：`cloudflared-learn.service` | 自动拉起 ✓ |
| 静态服务 8787 | `~/.hermes/learning-workbench/learning_workbench.py` | 手动 nohup（父进程 reparent 到 PID 1） | **不会自启，需手动** |
| 静态文件目录 | `~/.hermes/teaching/eval/` | 无 | — |

`learning_workbench.py` 的路由：`/teaching/<path>` → `~/.hermes/teaching/<path>`（源码第 334 行起）。

## Tunnel ingress（~/.cloudflared/config.yml）

```yaml
tunnel: 74afec9c-6d39-4afa-8be7-00de7b7a828d
credentials-file: /home/admin/.cloudflared/74afec9c-6d39-4afa-8be7-00de7b7a828d.json
ingress:
  - hostname: learn.yaolib.cc
    service: http://127.0.0.1:8787
  - hostname: novel.yaolib.cc
    path: /api/*
    service: http://127.0.0.1:8789
  - hostname: novel.yaolib.cc
    service: http://127.0.0.1:8788
  - service: http_status:404
```

改完 ingress 后：`sudo systemctl restart cloudflared-learn`

## 服务器重启后的操作

```bash
# 1. cloudflared 会自动起来（systemd）
# 2. 手动拉起 learning_workbench（关键！漏了网站就打不开）
cd ~/.hermes/learning-workbench
nohup python3 learning_workbench.py --port 8787 >/tmp/lw.log 2>&1 &
```

## 验证

```bash
ss -tlnp | grep 8787                    # learning_workbench 在监听
systemctl status cloudflared-learn      # tunnel active
curl -I https://learn.yaolib.cc/teaching/eval/summary.html   # 200
```
