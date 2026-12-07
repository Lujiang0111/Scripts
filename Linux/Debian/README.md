# Debian Tips

## apt search只搜索软件包名称

```shell
apt search -n nginx
```

## /root/.bashrc推荐配置

执行：

```shell
vim /root/.bashrc
```

在文件末尾添加：

```shell
# History configuration
HISTCONTROL=ignoreboth
shopt -s histappend
HISTSIZE=1000
HISTFILESIZE=2000

# Check terminal window size
shopt -s checkwinsize

# Xshell/Xftp terminal title and current directory
case "$TERM" in
    xterm*|rxvt*)
        PS1="\[\e]0;\u@\h: \w\a\]$PS1"
        ;;
    *)
        ;;
esac

# Enable bash completion
if ! shopt -oq posix; then
    if [ -f /usr/share/bash-completion/bash_completion ]; then
        . /usr/share/bash-completion/bash_completion
    elif [ -f /etc/bash_completion ]; then
        . /etc/bash_completion
    fi
fi
```
