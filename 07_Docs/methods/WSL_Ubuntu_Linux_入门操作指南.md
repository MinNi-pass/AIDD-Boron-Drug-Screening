# WSL Ubuntu / Linux 入门操作指南

这份指南面向刚开始使用 Linux 的场景。你当前电脑里的 Linux 环境是 WSL2 Ubuntu，可以理解为“运行在 Windows 里面的一套 Ubuntu Linux 系统”。

## 1. 先记住你的目录关系

Windows 路径和 Linux 路径写法不一样。

| Windows 里看到 | WSL Ubuntu 里对应 |
| --- | --- |
| `G:\WSL\shared\BNCT_AIDD` | `/mnt/g/WSL/shared/BNCT_AIDD` |
| `F:\Codex\02-projects\AIDD-Boron-Drug-Screening` | `/mnt/f/Codex/02-projects/AIDD-Boron-Drug-Screening` |
| `C:\Users\SYM\Desktop` | `/mnt/c/Users/SYM/Desktop` |

建议规则：

- Windows 和 Ubuntu 都要用的大文件，放到 `G:\WSL\shared\BNCT_AIDD`
- WSL 里访问它时，用 `/mnt/g/WSL/shared/BNCT_AIDD`
- 不要直接手动修改 `G:\WSL\Ubuntu\ext4.vhdx`，这是 Ubuntu 系统盘文件

## 2. 怎么打开 WSL Ubuntu

在 PowerShell 里输入：

```powershell
wsl
```

你已经把默认 WSL 发行版设置成 Ubuntu，所以直接 `wsl` 会进入 Ubuntu。

也可以明确指定：

```powershell
wsl -d Ubuntu
```

进入后，命令行一般会变成类似：

```bash
sym@电脑名:/mnt/f/Codex/02-projects/AIDD-Boron-Drug-Screening$
```

这说明你已经在 Linux 命令行里。

## 3. 怎么退出 Ubuntu

在 Ubuntu 里输入：

```bash
exit
```

就会回到 PowerShell。

如果要关闭所有 WSL 后台实例，在 PowerShell 里输入：

```powershell
wsl --shutdown
```

## 4. 最常用 Linux 命令

查看当前所在目录：

```bash
pwd
```

列出当前目录文件：

```bash
ls
```

列出详细信息：

```bash
ls -lh
```

进入目录：

```bash
cd /mnt/g/WSL/shared/BNCT_AIDD
```

返回上一级目录：

```bash
cd ..
```

回到 Ubuntu 用户主目录：

```bash
cd ~
```

创建目录：

```bash
mkdir -p /mnt/g/WSL/shared/BNCT_AIDD/downloads
```

复制文件：

```bash
cp source.txt target.txt
```

移动或改名：

```bash
mv old_name.txt new_name.txt
```

删除文件要谨慎：

```bash
rm file.txt
```

刚入门时，不建议使用 `rm -rf`，除非你非常确定路径没错。

## 5. 你的 BNCT/AIDD 推荐工作目录

Windows 里：

```text
G:\WSL\shared\BNCT_AIDD
```

Ubuntu 里：

```bash
/mnt/g/WSL/shared/BNCT_AIDD
```

建议用途：

| 子目录 | 用途 |
| --- | --- |
| `datasets` | 数据集、PDB、配体库 |
| `downloads` | 下载包、临时下载文件 |
| `projects` | 可跨系统使用的小项目 |
| `software` | Linux 软件包、源码包 |
| `tmp` | 临时文件 |

进入这个目录：

```bash
cd /mnt/g/WSL/shared/BNCT_AIDD
```

## 6. 你已经配置好的科研工具

PatchDock：

```bash
patch_dock.Linux
```

如果显示用法，例如：

```text
Usage: patch_dock.Linux <paramFile> <outFile>
```

说明可用。

GROMACS CUDA：

```bash
gmx --version
```

如果看到：

```text
GPU support: CUDA
```

说明当前 `gmx` 是 CUDA 版。

## 7. PatchDock 基本运行方式

PatchDock 用的是 PDB 文件，不是 PDBQT。

典型流程：

```bash
cd /mnt/g/WSL/shared/BNCT_AIDD/projects
mkdir -p patchdock_test
cd patchdock_test
```

准备两个文件：

```text
receptor.pdb
ligand.pdb
```

生成参数文件：

```bash
buildParams.pl receptor.pdb ligand.pdb 1.5 drug
```

运行 PatchDock：

```bash
patch_dock.Linux params.txt output.txt
```

生成前 10 个对接构象：

```bash
transOutput.pl output.txt 1 10
```

常见输出：

| 文件 | 含义 |
| --- | --- |
| `params.txt` | PatchDock 参数文件 |
| `output.txt` | 对接结果和 GSCS 分数 |
| `patch_dock.log` | 运行日志 |
| `output.txt.1.pdb` | 第 1 个对接构象 |

## 8. GROMACS 基本检查方式

查看版本：

```bash
gmx --version
```

查看某个命令帮助：

```bash
gmx pdb2gmx -h
```

GROMACS 文件建议放在：

```bash
/mnt/g/WSL/shared/BNCT_AIDD/projects/gromacs_runs
```

创建目录：

```bash
mkdir -p /mnt/g/WSL/shared/BNCT_AIDD/projects/gromacs_runs
```

## 9. Windows 和 Ubuntu 之间怎么传文件

最简单的方法：直接放到 `G:\WSL\shared\BNCT_AIDD`。

Windows 里复制文件到：

```text
G:\WSL\shared\BNCT_AIDD\downloads
```

Ubuntu 里访问：

```bash
cd /mnt/g/WSL/shared/BNCT_AIDD/downloads
ls
```

## 10. 安装包放哪里

Linux 相关安装包统一放：

```text
G:\WSL\installers
```

Ubuntu 里访问：

```bash
cd /mnt/g/WSL/installers
ls -lh
```

你当前已经移动过来的安装包包括：

```text
patchdock_installer_linux.zip
cudnn-linux-x86_64-9.1.0.70_cuda12-archive.tar.xz
```

## 11. 常见问题

### 找不到命令

例如：

```bash
patch_dock.Linux: command not found
```

先检查：

```bash
command -v patch_dock.Linux
echo $PATH
```

如果 `command -v` 没有输出，说明命令没有在 PATH 里。

### 不知道自己在哪个目录

输入：

```bash
pwd
```

### 不知道文件是否存在

输入：

```bash
ls -lh
```

或者指定路径：

```bash
ls -lh /mnt/g/WSL/shared/BNCT_AIDD
```

### 把 `ls -lh` 输成了 `1s -1h`

Linux 命令对字母和数字很敏感。

正确命令是：

```bash
ls -lh
```

这里的 `ls` 是两个小写字母：

- 第一个是小写字母 `l`
- 第二个是小写字母 `s`

参数 `-lh` 里的 `l` 也是小写字母 `l`，不是数字 `1`。

错误写法：

```bash
1s -1h
```

这个命令会报错：

```text
1s: command not found
```

含义是系统找不到叫 `1s` 的命令。

记忆方法：

- `ls` = list，列出文件
- `-l` = long，显示详细信息
- `-h` = human-readable，用 KB/MB/GB 显示大小

### 权限不够

如果看到 `Permission denied`，说明当前用户不能执行或写入。

给脚本加执行权限：

```bash
chmod +x script.sh
```

不建议刚入门时随便使用 `sudo` 修改系统目录。确实需要时，先确认命令含义。

## 12. 建议你的日常使用流程

1. 打开 PowerShell
2. 输入：

```powershell
wsl
```

3. 进入 BNCT/AIDD 共用目录：

```bash
cd /mnt/g/WSL/shared/BNCT_AIDD
```

4. 查看文件：

```bash
ls -lh
```

5. 进入项目或临时目录工作：

```bash
cd projects
```

6. 运行工具，例如：

```bash
gmx --version
patch_dock.Linux
```

7. 完成后退出：

```bash
exit
```

## 13. 初学者最重要的三条

第一，先用 `pwd` 确认自己在哪。

第二，先用 `ls -lh` 看清楚目录里有什么。

第三，删除文件前先确认路径，少用 `rm -rf`。
