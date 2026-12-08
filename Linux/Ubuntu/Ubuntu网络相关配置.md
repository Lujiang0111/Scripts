# Ubuntu网络相关配置

## 设置永久路由

**注意**：不要修改`/etc/netplan/50-cloud-init.yaml`，重启后会被`cloud-init`自动恢复

新建Netplan配置文件：

```shell
vim /etc/netplan/99-static-routes.yaml
```

写入静态路由配置：

```yaml
network:
  version: 2
  ethernets:
    enp8s0:
      routes:
        - to: 10.0.0.0/8
          via: 192.165.52.1
        - to: 192.160.0.0/12
          via: 192.165.52.1
```

保存文件后，使用以下命令测试并应用配置：

```shell
netplan try
```
