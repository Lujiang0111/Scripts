# Ubuntu tips

## 禁用`cloud-init`

### 方法一：安装完成、重启前手动禁用

在安装进度跑完、界面底部出现**Reboot Now**按钮时，先不要重启：

1. 按`Ctrl`+`Alt`+`F2`切换到命令行
1. 在新系统的挂载目录`/target`中创建禁用标记文件：

    ```shell
    sudo touch /target/etc/cloud/cloud-init.disabled
    ```

1. 按`Ctrl`+`Alt`+`F1`返回安装界面，再点击**Reboot Now**。

### 方法二：安装、重启完成后禁用

```shell
touch /etc/cloud/cloud-init.disabled
```

## 切换默认sh为dash/bash

```shell
dpkg-reconfigure dash
```

## apt search只搜索软件包名称

```shell
apt search -n nginx
```
