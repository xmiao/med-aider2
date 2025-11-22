"""
命令行界面模块
基于Click构建的智能体终端交互界面
"""
import click
import requests
import json
import sys
from typing import Optional
from rich.console import Console
from rich.panel import Panel
from rich.markdown import Markdown
from rich.prompt import Prompt
from rich import print as rprint

from src.core.config import config


console = Console()


class MedAiderCLI:
    """Med-Aider2 命令行界面"""
    
    def __init__(self, api_url: str = None):
        self.api_url = api_url or self._find_available_server()
        self.session_id = "cli_session"
    
    def _find_available_server(self) -> str:
        """自动寻找可用的服务器端口"""
        import socket
        from contextlib import closing
        
        # 尝试的端口范围
        ports_to_try = [8000, 8001, 8002, 8003, 8004, 8005, 8006, 8007, 8008, 8009, 8010]
        
        for port in ports_to_try:
            # 首先检查端口是否被占用
            with closing(socket.socket(socket.AF_INET, socket.SOCK_STREAM)) as sock:
                if sock.connect_ex(('localhost', port)) == 0:
                    # 端口被占用，检查是否是Med-Aider2服务器
                    api_url = f"http://localhost:{port}"
                    try:
                        response = requests.get(f"{api_url}/health", timeout=2)
                        if response.status_code == 200:
                            health_data = response.json()
                            if health_data.get('status') == 'healthy':
                                print(f"✅ 找到运行中的服务器: {api_url}")
                                return api_url
                    except:
                        continue
        
        # 如果没有找到可用的服务器
        print("❌ 错误: 未找到运行中的Med-Aider2服务器")
        print("请先启动服务器: python main.py")
        print("或手动指定服务器地址: python -m src.core.cli --api-url http://localhost:端口号 interactive")
        raise SystemExit(1)
    
    def test_connection(self) -> bool:
        """测试API连接"""
        try:
            response = requests.get(f"{self.api_url}/health", timeout=5)
            return response.status_code == 200
        except requests.exceptions.RequestException:
            return False
    
    def chat(self, message: str) -> Optional[dict]:
        """发送聊天消息"""
        try:
            response = requests.post(
                f"{self.api_url}/chat",
                json={
                    "message": message,
                    "session_id": self.session_id
                },
                timeout=120  # 增加超时时间到120秒，适应复杂的临床推理
            )
            return response.json()
        except requests.exceptions.RequestException as e:
            console.print(f"[red]连接错误: {e}[/red]")
            return None
    
    def stream_chat(self, message: str) -> bool:
        """流式聊天消息"""
        try:
            response = requests.post(
                f"{self.api_url}/chat/stream",
                json={
                    "message": message,
                    "session_id": self.session_id
                },
                stream=True,
                timeout=120
            )
            
            if response.status_code == 200:
                console.print("[dim]开始接收流式响应...[/dim]")
                
                full_response = ""
                for line in response.iter_lines():
                    if line:
                        line = line.decode('utf-8')
                        if line.startswith('data: '):
                            data = line[6:]  # 移除 'data: ' 前缀
                            try:
                                event = json.loads(data)
                                event_type = event.get('type')
                                
                                if event_type == 'start':
                                    console.print(f"[dim]会话开始: {event.get('session_id')}[/dim]")
                                elif event_type == 'instruction':
                                    console.print(f"[green]✅ {event.get('content')}[/green]")
                                elif event_type == 'thinking':
                                    console.print(f"[yellow]🧠 {event.get('content')}[/yellow]")
                                elif event_type == 'reasoning':
                                    console.print(f"[cyan]🔍 {event.get('content')}[/cyan]")
                                elif event_type == 'reasoning_chunk':
                                    content = event.get('content', '')
                                    sys.stdout.write(content)
                                    sys.stdout.flush()
                                    full_response += content
                                elif event_type == 'reasoning_end':
                                    console.print(f"[cyan]✅ {event.get('content')}[/cyan]")
                                elif event_type == 'response_start':
                                    console.print(f"[green]📋 {event.get('content')}[/green]")
                                elif event_type == 'chunk':
                                    content = event.get('content', '')
                                    # 使用sys.stdout.write确保实时输出
                                    sys.stdout.write(content)
                                    sys.stdout.flush()
                                    full_response += content
                                elif event_type == 'stats':
                                    console.print(f"[dim]📊 {event.get('content')}[/dim]")
                                elif event_type == 'error':
                                    console.print(f"[red]❌ 错误: {event.get('content')}[/red]")
                                    return False
                                elif event_type == 'end':
                                    success = event.get('success', False)
                                    if success and len(full_response) > 0:
                                        console.print(f"\n[green]✅ 响应完成 (总长度: {len(full_response)} 字符)[/green]")
                                        return True
                                    else:
                                        console.print(f"\n[red]❌ 响应失败[/red]")
                                        return False
                                    
                            except json.JSONDecodeError:
                                console.print(f"[yellow]⚠️ 无法解析JSON: {data[:50]}...[/yellow]")
                
                return True
            else:
                console.print(f"[red]流式请求失败: {response.status_code}[/red]")
                return False
                
        except requests.exceptions.RequestException as e:
            console.print(f"[red]流式连接错误: {e}[/red]")
            return False
    
    def clear_memory(self) -> bool:
        """清除对话记忆"""
        try:
            response = requests.post(
                f"{self.api_url}/memory/clear",
                json={"session_id": self.session_id}
            )
            return response.status_code == 200
        except requests.exceptions.RequestException:
            return False
    
    def get_config(self) -> Optional[dict]:
        """获取配置信息"""
        try:
            response = requests.get(f"{self.api_url}/config")
            return response.json()
        except requests.exceptions.RequestException:
            return None
    
    def _generate_summary_response(self, original_question: str, thinking_process: str, final_response: str) -> str:
        """根据原始问题、思考过程和最终回答生成总结性响应"""
        
        # 提取思考过程中的关键信息
        thinking_lines = thinking_process.split('\n')
        reasoning_steps = []
        
        for line in thinking_lines:
            if line.strip().startswith('### 步骤'):
                reasoning_steps.append(line.strip())
            elif line.strip() and not line.strip().startswith('#') and not line.strip().startswith('*'):
                # 添加非标题行的内容
                if reasoning_steps:
                    reasoning_steps[-1] += f"\n{line.strip()}"
        
        # 构建简洁的总结性响应
        summary_parts = []
        
        # 1. 问题回顾
        summary_parts.append(f"## 📋 问题回顾")
        summary_parts.append(f"**原始问题**: {original_question}")
        summary_parts.append("")
        
        # 2. 关键推理步骤摘要
        summary_parts.append("## 🧠 关键推理步骤")
        if reasoning_steps:
            for i, step in enumerate(reasoning_steps[:3], 1):  # 只显示前3个关键步骤
                # 提取步骤标题和关键内容
                step_lines = step.split('\n')
                if step_lines:
                    summary_parts.append(f"**步骤 {i}**: {step_lines[0].replace('### 步骤', '').strip()}")
                    if len(step_lines) > 1:
                        # 提取关键信息（避免重复）
                        key_info = step_lines[1].strip()
                        if key_info and not key_info.startswith('*') and len(key_info) < 100:
                            summary_parts.append(f"   - {key_info}")
                summary_parts.append("")
        else:
            summary_parts.append("基于临床推理框架进行系统分析...")
            summary_parts.append("")
        
        # 3. 核心建议（从最终答案中提取关键信息）
        summary_parts.append("## 💡 核心建议")
        
        # 从最终答案中提取关键建议
        final_lines = final_response.split('\n')
        key_recommendations = []
        
        for line in final_lines:
            line = line.strip()
            if line and not line.startswith('#') and not line.startswith('*'):
                # 提取关键建议（避免重复内容）
                if "建议" in line or "检查" in line or "治疗" in line or "评估" in line:
                    if len(line) < 150:  # 避免过长的行
                        key_recommendations.append(line)
        
        if key_recommendations:
            for rec in key_recommendations[:3]:  # 只显示前3个关键建议
                summary_parts.append(f"• {rec}")
        else:
            # 如果无法提取，使用简化的最终答案
            if len(final_response) > 200:
                summary_parts.append(final_response[:200] + "...")
            else:
                summary_parts.append(final_response)
        
        summary_parts.append("")
        
        # 4. 下一步行动
        summary_parts.append("## 🚀 下一步行动")
        summary_parts.append("基于以上分析，建议：")
        summary_parts.append("1. 执行推荐的影像学检查")
        summary_parts.append("2. 完善相关实验室检查")
        summary_parts.append("3. 根据检查结果制定进一步诊疗计划")
        
        return "\n".join(summary_parts)


@click.group()
@click.option('--api-url', default=None, help='API服务器地址')
@click.pass_context
def cli(ctx, api_url):
    """Med-Aider2 智能体命令行界面"""
    ctx.ensure_object(dict)
    ctx.obj['cli'] = MedAiderCLI(api_url)


@cli.command()
@click.option('--stream', is_flag=True, help='启用流式输出模式')
@click.pass_context
def interactive(ctx, stream):
    """进入交互式对话模式"""
    cli_instance = ctx.obj['cli']
    
    # 测试连接
    if not cli_instance.test_connection():
        console.print("[red]错误: 无法连接到API服务器[/red]")
        console.print(f"请确保服务器正在运行: {cli_instance.api_url}")
        return
    
    mode_info = "[bold cyan]流式模式[/bold cyan]" if stream else "[bold yellow]标准模式[/bold yellow]"
    
    console.print(Panel.fit(
        f"[bold green]欢迎使用 Med-Aider2 智能体[/bold green]\n"
        f"模式: {mode_info}\n"
        "输入 'quit' 或 'exit' 退出\n"
        "输入 'clear' 清除对话记忆\n"
        "输入 'help' 查看帮助\n"
        "输入 'mode' 切换流式/标准模式",
        title="智能体终端"
    ))
    
    while True:
        try:
            user_input = Prompt.ask("\n[bold blue]您[/bold blue]")
            
            if user_input.lower() in ['quit', 'exit', '退出']:
                console.print("[yellow]再见！[/yellow]")
                break
            elif user_input.lower() in ['clear', '清除']:
                if cli_instance.clear_memory():
                    console.print("[green]对话记忆已清除[/green]")
                else:
                    console.print("[red]清除记忆失败[/red]")
                continue
            elif user_input.lower() in ['help', '帮助']:
                console.print(Panel.fit(
                    "[bold]可用命令:[/bold]\n"
                    "- quit/exit/退出: 退出程序\n"
                    "- clear/清除: 清除对话记忆\n"
                    "- help/帮助: 显示此帮助信息\n"
                    "- mode: 切换流式/标准模式\n"
                    "- 其他任何输入: 与智能体对话",
                    title="帮助"
                ))
                continue
            elif user_input.lower() in ['mode', '模式']:
                stream = not stream
                mode_info = "[bold cyan]流式模式[/bold cyan]" if stream else "[bold yellow]标准模式[/bold yellow]"
                console.print(f"[green]已切换到 {mode_info}[/green]")
                continue
            
            if stream:
                # 流式模式
                console.print(f"[dim]正在发送流式请求...[/dim]")
                success = cli_instance.stream_chat(user_input)
                if not success:
                    console.print("[red]流式请求失败[/red]")
            else:
                # 标准模式
                console.print("[dim]正在发送请求到智能体...[/dim]")
                with console.status("[bold green]智能体正在思考...[/bold green]"):
                    result = cli_instance.chat(user_input)
                
                if result and result.get('success'):
                    response_text = result.get('response', '')
                    
                    # 显示交互过程
                    console.print(f"[dim]请求时间: {result.get('timestamp', '未知')}[/dim]")
                    console.print(f"[dim]会话ID: {result.get('session_id', '未知')}[/dim]")
                    
                    # 处理智能体响应
                    if response_text:
                        # 检查响应是否包含多个思考块（基于观察到的输出格式）
                        if "🧠 思考过程" in response_text and "💡 核心答案" in response_text and "💡 最终答案" in response_text:
                            # 分离思考过程、核心答案和最终答案
                            think_start = response_text.find("🧠 思考过程")
                            core_start = response_text.find("💡 核心答案")
                            final_start = response_text.find("💡 最终答案")
                            
                            if think_start != -1 and core_start != -1 and final_start != -1:
                                # 提取思考过程
                                thinking_process = response_text[think_start:core_start].strip()
                                
                                # 提取核心答案
                                core_answer = response_text[core_start:final_start].strip()
                                
                                # 提取最终答案
                                final_answer = response_text[final_start:].strip()
                                
                                # 显示思考过程
                                console.print(Panel(
                                    Markdown(thinking_process),
                                    title="[bold yellow]🧠 思考过程[/bold yellow]",
                                    border_style="yellow"
                                ))
                                
                                # 显示核心答案
                                console.print(Panel(
                                    Markdown(core_answer),
                                    title="[bold cyan]💡 核心答案[/bold cyan]",
                                    border_style="cyan"
                                ))
                                
                                # 显示最终答案
                                console.print(Panel(
                                    Markdown(final_answer),
                                    title="[bold green]💡 最终答案[/bold green]",
                                    border_style="green"
                                ))
                                
                                # 生成并显示总结性响应
                                summary_response = cli_instance._generate_summary_response(user_input, thinking_process, final_answer)
                                console.print(Panel(
                                    Markdown(summary_response),
                                    title="[bold magenta]📋 总结答案[/bold magenta]",
                                    border_style="magenta"
                                ))
                            else:
                                # 如果无法正确分离，直接显示响应
                                md = Markdown(response_text)
                                console.print(Panel(
                                    md,
                                    title="[bold green]智能体[/bold green]",
                                    border_style="green"
                                ))
                        else:
                            # 如果没有特定格式，直接显示响应
                            md = Markdown(response_text)
                            console.print(Panel(
                                md,
                                title="[bold green]智能体[/bold green]",
                                border_style="green"
                            ))
                    
                    # 显示响应统计
                    response_length = len(response_text)
                    console.print(f"[dim]响应长度: {response_length} 字符[/dim]")
                else:
                    error_msg = result.get('error', '未知错误') if result else '连接失败'
                    console.print(f"[red]错误: {error_msg}[/red]")
                
        except KeyboardInterrupt:
            console.print("\n[yellow]程序被中断[/yellow]")
            break
        except EOFError:
            console.print("\n[yellow]输入结束，退出程序[/yellow]")
            break
        except Exception as e:
            console.print(f"[red]发生错误: {e}[/red]")


@cli.command()
@click.argument('message')
@click.pass_context
def chat(ctx, message):
    """发送单条消息给智能体"""
    cli_instance = ctx.obj['cli']
    
    if not cli_instance.test_connection():
        console.print("[red]错误: 无法连接到API服务器[/red]")
        return
    
    result = cli_instance.chat(message)
    
    if result and result.get('success'):
        console.print(Panel(
            result.get('response', ''),
            title="[bold green]智能体响应[/bold green]",
            border_style="green"
        ))
    else:
        error_msg = result.get('error', '未知错误') if result else '连接失败'
        console.print(f"[red]错误: {error_msg}[/red]")


@cli.command()
@click.pass_context
def clear(ctx):
    """清除当前会话的记忆"""
    cli_instance = ctx.obj['cli']
    
    if cli_instance.clear_memory():
        console.print("[green]对话记忆已清除[/green]")
    else:
        console.print("[red]清除记忆失败[/red]")


@cli.command()
@click.pass_context
def status(ctx):
    """检查系统状态"""
    cli_instance = ctx.obj['cli']
    
    # 测试连接
    if cli_instance.test_connection():
        console.print("[green]✓ API服务器连接正常[/green]")
        
        # 获取配置信息
        config_info = cli_instance.get_config()
        if config_info:
            console.print(Panel.fit(
                f"模型: {config_info.get('model', '未知')}\n"
                f"温度: {config_info.get('temperature', '未知')}\n"
                f"最大令牌数: {config_info.get('max_tokens', '未知')}",
                title="系统配置"
            ))
    else:
        console.print("[red]✗ 无法连接到API服务器[/red]")
        console.print(f"请确保服务器正在运行: {cli_instance.api_url}")


@cli.command()
@click.pass_context
def config_info(ctx):
    """显示当前配置信息"""
    console.print(Panel.fit(
        f"API服务器: {ctx.obj['cli'].api_url}\n"
        f"会话ID: {ctx.obj['cli'].session_id}\n"
        f"OpenAI模型: {config.AGENT_MODEL}\n"
        f"温度: {config.AGENT_TEMPERATURE}",
        title="CLI配置"
    ))


if __name__ == "__main__":
    cli()
