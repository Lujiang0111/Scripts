# Ubuntu网络相关配置

## 设置静态IP地址和路由

**注意**：必须先禁用`cloud-init`，否则配置文件重启后会被恢复

编辑Netplan配置文件：

```shell
vim /etc/netplan/00-installer-config.yaml
```

添加自定义设置：

```yaml
network:
  version: 2
  ethernets:
    enp1s0:
      dhcp4: no
      dhcp6: no
      accept-ra: no
      addresses:
        - 172.28.8.23/24
        - "fd08::23/64"
      routes:
        - to: 0.0.0.0/0
          via: 172.28.8.21
          on-link: true
        - to: ::/0
          via: fd08::21
          on-link: true
        - to: 10.0.0.0/8
          via: 192.165.52.1
        - to: 192.165.52.0/24
          via: 192.165.52.1
      nameservers:
        addresses: [172.28.8.21, fd08::21]
        search: []
```

保存文件后，使用以下命令测试并应用配置：

```shell
netplan try
```
