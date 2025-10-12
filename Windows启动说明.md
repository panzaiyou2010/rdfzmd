# Windows 快速启动说明

## 方式一：使用批处理脚本 (.bat)

双击运行 `start.bat` 文件，或在命令提示符中执行：

```cmd
start.bat
```

## 方式二：使用 PowerShell 脚本 (.ps1)

在 PowerShell 中执行：

```powershell
.\start.ps1
```

**PowerShell 高级选项：**

```powershell
# 指定端口
.\start.ps1 -Port 8080

# 指定主机和端口
.\start.ps1 -Host 127.0.0.1 -Port 8080

# 查看帮助
.\start.ps1 -Help
```

## 注意事项

1. **PowerShell 执行策略**: 如果 PowerShell 脚本无法运行，请以管理员身份运行 PowerShell 并执行：
   ```powershell
   Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
   ```

2. **Python 版本**: 确保已安装 Python 3.11 或 3.12，并添加到系统 PATH

3. **首次运行**: 首次运行会自动创建虚拟环境并安装依赖，需要一些时间

4. **服务访问**: 启动成功后访问 http://localhost:8000/docs 查看 API 文档

## 故障排除

- 如果遇到权限问题，请以管理员身份运行
- 如果 Python 未找到，请检查 PATH 环境变量
- 如果依赖安装失败，可能是网络问题，可以使用国内镜像源