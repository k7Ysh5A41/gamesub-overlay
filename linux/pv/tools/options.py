# SPDX-License-Identifier: GPL-3.0-only
from common import *
from gamesub_overlay.hud_style import resolve
from gamesub_overlay.i18n import tr as t
# Additional strings specific to the Linux interface.
strings='''Bilingual subtitles|双语字幕|Subtítulos bilingües
Single-language text|单语显示|Modo de un solo idioma
Lyrics, police radio, NPCs and radio|适用于歌词、警用播报、NPC 和电台|Letras, policía, peatones y radio
Show the translation and original when both are available.|有译文和原文时显示两行。内容相同或缺少一种时只显示一行。|Muestra traducción y original cuando ambos estén disponibles.
Select a translation language for bilingual subtitles.|中英双语请将下方的字幕语言设为简体中文或繁體中文。|Selecciona un idioma de traducción para ver ambos textos.
Check subtitle packs|检查字幕库更新|Actualizar subtítulos
Check fingerprints|检查指纹库更新|Actualizar huellas
Check HUD|检查 HUD 更新|Actualizar HUD
Use built-in HUD|恢复内置 HUD|Restaurar HUD
Full library with mission lyrics|完整库与剧情歌词|Biblioteca completa
Use installed full library|使用已安装的完整库|Usar biblioteca completa
Import three parts|导入完整库三分卷|Importar tres partes
Recover interrupted update|恢复中断的指纹更新|Recuperar actualización
Launch after closing PV|安装数据更新前请退出 PV，外部数据库保持只读|Cierra PV para instalar. Fuentes externas de solo lectura
Full data only|需下载 4.67 GiB，预留 14 GiB。仅提取数据库，保留标准库|4.67 GiB de descarga. Guarda solo los datos, no el reproductor
Choose the three-part folder|选择放有 .001、.002、.003 三卷的目录，预留 9 GiB|Elige la carpeta con .001, .002 y .003
Select again to install|再次确认安装|Confirmar instalación
Writing data|正在安装，请勿退出|Instalando. No salgas
HUD code from Veyra|将加载 Veyra-LocalizationPlus 官方 HUD 代码，再按 A 安装|Pulsa A para instalar el código HUD oficial de Veyra
Current|已是最新|Actual
Unavailable|无匹配更新|No disponible
No matching patch|无匹配补丁|Sin parche compatible
Update available|可安装|Disponible
Newer installed|本机版本更高|Versión local más reciente
Check failed|检查失败|Error de verificación
Stereo media filter|电台与歌曲立体声筛选|Filtro estéreo
Police in main worker|在识别进程内搜索警频|Policía en el motor principal
Use if separate police search times out|独立警频进程启动超时时可开启，默认并行搜索|Actívalo si el proceso policial se bloquea
Reject mono dialogue false matches|过滤左右声道音量差过大的匹配，漏识别歌曲时可关闭|Desactívalo si descarta canciones
Recognition retries|识别重启次数|Reintentos del motor
Mission lyrics|剧情歌词|Letras de misión
Instrumental|间奏|Interludio
Export diagnostics|导出诊断 ZIP|Exportar diagnóstico
Choose an output folder. Audio is excluded.|选择保存诊断 ZIP 的位置，不包含录音|Elige una carpeta. No incluye audio
Custom layout|自定义布局|Diseño personalizado
Edit layout|手动调整布局|Editar diseño
Component|调整对象|Componente
Horizontal|水平位置|Posición horizontal
Vertical|垂直位置|Posición vertical
Scale|缩放|Escala
Line width|每行宽度|Ancho de línea
Adjusting values enables a custom layout|调整位置或大小会开启自定义布局，按 X 预览，B 返回|Los ajustes activan el diseño. X vista previa, B volver
Custom layout overrides preset positions|自定义布局正在覆盖预设位置，可在画面与布局中关闭|El diseño personalizado sustituye las posiciones
Recognition|识别与声音|Reconocimiento
Subtitles|字幕样式|Subtítulos
Lyrics & police|歌词与警务|Letras y policía
Canvas|画面与布局|Pantalla
Databases|数据库|Bases de datos
Diagnostics|运行诊断|Diagnóstico
Preferences|偏好设置|Preferencias
Enable GameSub|启用 GameSub|Activar GameSub
PV channels|识别使用的声道|Canales de PV
All channels|全部声道|Todos
Front L / R|仅立体声音源|Frontal izq. / der.
Centre or mono|仅单声道音源|Central o mono
Pedestrian mode|路人识别模式|Modo de peatones
Precision|精确|Precisión
Completion|补全|Completar
Fast police scan|快速扫描警务频道|Escaneo policial rápido
Timing|字幕时间偏移|Sincronización
Red|红色分量|Rojo
Green|绿色分量|Verde
Blue component|蓝色分量|Azul
Lyrics size|歌词大小|Tamaño de letras
Status position|警务状态卡位置|Posición de estado
Keep inside 16∶9|限制在居中 16∶9 画幅内|Mantener en 16∶9
Render height|字幕渲染高度|Resolución vertical
Opacity|整体不透明度|Opacidad
Load layout JSON|导入自定义布局|Importar diseño JSON
Clear layout|取消自定义布局|Quitar diseño
Preview HUD|预览游戏内效果|Vista previa
Get enabled databases|下载已启用的库|Descargar bases activas
Import ZIPs from folder|从文件夹导入 ZIP|Importar archivos ZIP
Use existing GameSub|使用已有 GameSub 目录|Usar GameSub existente
Use local library|切回本机数据库|Volver a la base local
Current folder|当前数据库目录|Carpeta actual
Ready|就绪|Lista
Not installed|未安装|Sin instalar
Input path|识别音源 / 状态|Ruta / estado
Song / police events|歌曲 / 警用播报事件|Música / radio policial
PV input|识别混音格式|Entrada de PV
Backend|识别进程|Motor
Events / uploads|识别事件 / 画面更新|Eventos / imágenes
Dropped packets|丢弃的音频包|Paquetes perdidos
Last message|最近错误|Último error
Restart recognition|重新加载识别引擎|Reiniciar motor
Record PV audio|保存识别用音频 WAV|Grabar audio WAV
Recording folder|录音目录|Carpeta de grabación
Startup notice|游戏内启动提示|Avisos de inicio
Interface language|界面语言|Idioma de la interfaz
Subtitle language|字幕语言|Idioma de subtítulos
Follow interface|跟随界面|Según interfaz
Upstream update notice|检查原版更新|Avisos de actualización
Reset preferences|恢复默认设置|Restablecer
Reset now|再次确认恢复默认|Confirmar restablecer
On|开启|Sí
Off|关闭|No
Not connected|未连接|Sin conexión
Last session|上次运行|Última sesión
Live|运行中|En vivo
Waiting|等待中|En espera
Choose this folder|选择当前目录|Elegir esta carpeta
Parent folder|上级目录|Carpeta superior
Back|返回|Volver
Adjust|调整|Ajustar
Tabs|切页|Páginas
Select|选择|Elegir
Preview|预览|Vista
Exit|退出|Salir
Cancel|取消|Cancelar
Saved|已保存|Guardado
None|无|Ninguno
Enabled libraries|已启用的库|Bases activas
Local audio only|只读取 PV 自身音频，保持原有播放声道|Solo audio de PV, sin cambiar la salida
Earlier with positive values|正值提前显示，负值延后显示|Los valores positivos adelantan los subtítulos
Select a folder containing the original ZIP files|选择放有官方 ZIP 的文件夹，无需解压|Elige la carpeta con los ZIP originales
Choose the folder containing resources.json|选择含 resources.json 的目录，原文件保持不变|Elige la carpeta que contiene resources.json
The police pack needs about 12 GB free|警务库需约 12 GB 临时空间，可单独下载|La base policial necesita unos 12 GB libres
Download requires GitHub|从 GitHub 下载缺少的库，支持断点续传|Descarga reanudable de GitHub
Recordings use disk space until switched off|持续写入 WAV，测试结束请关闭|Desactiva la grabación al terminar
No translation pack means English dialogue|未安装相应语言包时显示英文原文|Sin traducción se muestra el original
Open settings to check upstream only|仅打开设置时检查上游原版，不自动更新|Solo se comprueba la versión original
Applies to the PV overlay only|仅调整 PV 内的字幕画面|Solo afecta a la interfaz dentro de PV
No downloads during gameplay|游戏插件不会自动下载文件|El complemento no descarga archivos
Upstream release|原版最新版本|Versión original
Save / exit|保存并退出|Guardar y salir
Switch page|切换页面|Cambiar página'''
strings={v[0]:v[1:] for v in [x.split('|') for x in strings.splitlines()]}
def loc(v):
    if v not in strings:return t(v)
    lang=i18n.current()
    if lang=='zh-Hans':return strings[v][0]
    if lang=='zh-Hant':
        from gamesub_overlay.hud_i18n import traditional
        return traditional().translate(strings[v][0])
    if lang=='es':return strings[v][1]
    return v
TABS=['Recognition','Subtitles','Lyrics & police','Canvas','Databases','Diagnostics','Preferences']
ON={False:'Off',True:'On'}
POS={'topLeft':'Top left','bottomRight':'Bottom right'}
SIZES={0:'Small',1:'Medium',2:'Large'}
COLORS={'':'White (default)','black':'Black','pink':'Pink','blue':'Blue','yellow':'Yellow'}
LIBS={'radio':'Radio','music':'Music','npc':'Pedestrians','police':'Police'}
SCENES={**LIBS,'mission':'Mission lyrics','instrumental':'Instrumental'}
HELP={'pv_dual':'Show the translation and original when both are available.',
 '!scan-subtitles':'Launch after closing PV','!scan-recognition':'Launch after closing PV',
 '!full':'Full data only','!parts':'Choose the three-part folder','police_in_process':'Use if separate police search times out','media_stereo_filter':'Reject mono dialogue false matches','!export':'Choose an output folder. Audio is excluded.','offset_ms':'Earlier with positive values','!import':'Select a folder containing the original ZIP files',
 '!external':'Choose the folder containing resources.json','!fetch':'Download requires GitHub','police':'The police pack needs about 12 GB free',
 'record':'Recordings use disk space until switched off','subtitle_language':'No translation pack means English dialogue',
 'check_updates':'Open settings to check upstream only'}
def rows(s,tab,d,u):
    langs=i18n.ui_languages()
    from gamesub.resources import is_valid_locale
    codes={**langs,**{p.parent.name:i18n.language_name(p.parent.name) for p in (P(s.data_dir)/'languages').glob('*/*') if is_valid_locale(p.parent.name) and (p.name=='pack.json' or p.suffix=='.sqlite')}}
    color=dict(COLORS)
    if s.caption_color not in color:color[s.caption_color]=s.caption_color
    ready=available(s.data_dir)
    return [
    [('enabled','Enable GameSub',ON),('mix','PV channels',{0:'All channels',1:'Front L / R',2:'Centre or mono'}),
    *[(k,v,ON) for k,v in LIBS.items()],('npc_mode','Pedestrian mode',{0:'Precision',1:'Completion'}),('police_fast_scan','Fast police scan',ON),
    ('police_in_process','Police in main worker',ON),('media_stereo_filter','Stereo media filter',ON)],
    [('pv_dual','Bilingual subtitles',ON),
    ('subtitle_language','Subtitle language',{'':'Follow interface',**codes}),
    *([] if s.display_mode==2 else [('display_mode','Single-language text',{0:'Translation first',1:'Original only'})]),
    ('position','Dialogue position',{'belowOfficial':'Bottom','aboveOfficial':'Above the bottom','top':'Top'}),
    ('size','Size',{-1:'Extra small',**SIZES,3:'Extra large'}),('offset_ms','Timing',(-5000,5000,50,' ms')),
    ('caption_color','Subtitle colour',color),('rgb0','Red',(0,255,1,'')),('rgb1','Green',(0,255,1,'')),('rgb2','Blue component',(0,255,1,''))],
    [('music_position','Lyrics position',{'right':'Right','left':'Left','top':'Top','bottom':'Bottom'}),('music_size','Lyrics size',SIZES),
    ('police_display_mode','Police status card',{1:'Show',0:'Hide'}),('police_radio_position','Police radio position',{**POS,'aboveMinimap':'Above the minimap','belowWanted':'Below the wanted stars'}),
    ('police_status_position','Status position',POS),('!demo2','Preview HUD','›')],
    [('fit_16x9','Keep inside 16∶9',ON),('render_height','Render height',{i:f'{i}p' for i in (720,900,1080,1440)}),
    ('hud_opacity','Opacity',(10,100,5,'%')),('reduced_motion','Reduce motion',ON),
    ('!edit','Edit layout','›'),('!layout','Load layout JSON',P(s.custom_layout).name or '›'),('!clear','Clear layout','›'),('!demo','Preview HUD','›')],
    [('!fetch','Get enabled databases','›'),('!import','Import ZIPs from folder','›'),('!external','Use existing GameSub','›'),('!local','Use local library','›'),
    ('!full','Use installed full library' if has_mission(FULL) else 'Full library with mission lyrics','›'),
    ('!parts','Import three parts','›'),
    ('!scan-subtitles','Check subtitle packs',language(s)),('!scan-recognition','Check fingerprints','›'),
    ('!scan-hud','Check HUD',s.hud_revision[:10] or '0.3.2'),
    *([('!builtin','Use built-in HUD','›')] if s.hud_revision else []),
    *([('!recover','Recover interrupted update','›')] if (P(s.data_dir)/'.updates/recognition-work').exists() else []),
    ('@mission','Mission lyrics',loc('Ready' if has_mission(s.data_dir) else 'Not installed')),
    ('@dir','Current folder',s.data_dir),*[('@'+k,v,loc('Ready' if k in ready else 'Not installed')) for k,v in LIBS.items()]],
    [('@pv','PV input',f"{d.get('rate',0)} Hz    /    {d.get('channels',0)} ch" if d else loc('Not connected')),
    ('@samples','Input path',f"{d.get('input','—')}  /  {d.get('output_status','—')}"),
    ('@songs','Song / police events',f"{d.get('music_hits',0)}   /   {d.get('police_lines',0)}"),
    ('@backend','Backend',str(d.get('loaded',0))+'   '+d.get('active','') if d.get('ready') else loc('Waiting')),
    ('@hit','Events / uploads',f"{d.get('hit',0)}   /   {d.get('uploads',0)}"),('@drop','Dropped packets',str(d.get('drops',0))),
    ('@restarts','Recognition retries',str(d.get('restarts',0))+('   /   '+str(d['retry_seconds'])+' s' if d.get('retry_seconds') else '')),
    ('@error','Last message',d.get('error') or loc('None')),('!restart','Restart recognition','›'),
    ('record','Record PV audio',ON),('!rec','Recording folder',s.record_dir),('!export','Export diagnostics','›')],
    [('ui_language','Interface language',langs),('notice','Startup notice',ON),('check_updates','Upstream update notice',ON),
    ('@version','Upstream release',u or '—'),('!reset','Reset preferences','›'),('!exit','Save / exit','›')]][tab]


def offers(doc):
    labels={'current':'Current','failed':'Check failed','full-required':'No matching patch','newer':'Newer installed',
            'missing-audio':'Not installed'}
    result=[]
    for rid,row in doc['entries'].items():
        mode=row.get('mode')
        title=next((LIBS[k] for k,ids in LIBRARY_RESOURCES.items() if rid in ids),'HUD' if rid=='hud' else rid)
        if mode=='available' and row.get('selection'):
            size=row.get('tag') or f"{row.get('bytes',0)/1048576:.2f} MiB"
            result.append(('!apply-'+rid,title,loc('Update available')+'   '+size))
        else:result.append(('@result-'+rid,title,loc(labels.get(mode,'Unavailable'))))
    return result
