# 开门桌宠

一个敲门触发动画的 Windows 桌宠。敲敲门，原创幽灵就会出来探头。当前公开版的内置动画为静音。

## 运行

下载 [Windows 10/11 64 位便携版](https://github.com/ggg2046/kaimen-pet/releases/latest)，在发布页的 Assets 中选择 `kaimen-pet-windows-x64.zip`。完整解压后，双击 `启动桌宠.cmd`。便携版自带运行环境。

**从源码运行**：需要 Windows 10/11 和 Python 3.10+。在仓库目录运行：

```powershell
python -m pip install -r requirements.txt
python pet.py
```

## 操作

- 单击门板敲门。点击处会弹出敲击贴纸，幽灵出现后会自动缩回门后。
- 按住拖动可移动桌宠。
- 右键菜单可暂停、调整大小、开启水平移动或退出。
