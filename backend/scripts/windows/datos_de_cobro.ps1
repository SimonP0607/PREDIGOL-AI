# PrediGol: mis datos de cobro (SEG-051, SEG-052). A nombre de quién sale el pago, la llave Bre-B y la imagen del QR.
# Los escribe el dueño en esta ventana y van cifrados a su servidor (predigolctl payment). No se guardan en este PC ni pasan por ningún chat.
# -Foto CARPETA: deja ahí un retrato de cada paso, con datos inventados, sin abrir la ventana ni hablar con el servidor.
# -Probar: habla con el servidor sin abrir la ventana ni publicar nada: qué hay, y dos envíos que tiene que rechazar.
# -Instalar: se copia a PrediGol\Cobros y deja su acceso directo en el escritorio. Entra con el «predigol» de ~/.ssh/config de ese PC.
param([string]$Foto = '', [switch]$Probar, [switch]$Instalar)
$ErrorActionPreference = 'Stop'
if ($Instalar) {
  $casa = "$env:USERPROFILE\PrediGol\Cobros"
  New-Item -ItemType Directory -Force $casa | Out-Null
  if ($PSCommandPath -ne "$casa\datos_de_cobro.ps1") { Copy-Item $PSCommandPath "$casa\datos_de_cobro.ps1" -Force }
  $icono = Get-ChildItem "$env:LOCALAPPDATA\Google\Chrome\User Data\Default\Web Applications" -Recurse -Filter 'PrediGol.ico' -ErrorAction SilentlyContinue | Select-Object -First 1
  if ($icono) { Copy-Item $icono.FullName "$casa\PrediGol.ico" -Force }
  $l = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path ([Environment]::GetFolderPath('Desktop')) 'Mis datos de cobro.lnk'))
  $l.TargetPath = "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe"
  $l.Arguments = '-NoProfile -ExecutionPolicy Bypass -STA -WindowStyle Hidden -File "' + "$casa\datos_de_cobro.ps1" + '"'
  $l.WorkingDirectory = $casa; $l.WindowStyle = 7
  $l.Description = 'A nombre de quién y a qué llave pagan los lectores de PrediGol'
  if (Test-Path "$casa\PrediGol.ico") { $l.IconLocation = "$casa\PrediGol.ico,0" }
  $l.Save()
  Write-Output 'Hecho: «Mis datos de cobro» está en el escritorio.'
  return
}
Add-Type -AssemblyName PresentationFramework, PresentationCore, WindowsBase

[xml]$plano = @'
<Window xmlns="http://schemas.microsoft.com/winfx/2006/xaml/presentation" xmlns:x="http://schemas.microsoft.com/winfx/2006/xaml"
        Title="PrediGol - Mis datos de cobro" Width="540" SizeToContent="Height" WindowStartupLocation="CenterScreen" ResizeMode="CanMinimize"
        Background="#0A110E" Foreground="#F2F5F3" FontFamily="Segoe UI" FontSize="15" UseLayoutRounding="True">
  <Window.Resources>
    <Style TargetType="TextBlock"><Setter Property="Foreground" Value="#F2F5F3"/><Setter Property="TextWrapping" Value="Wrap"/></Style>
    <Style x:Key="Nota" TargetType="TextBlock"><Setter Property="Foreground" Value="#98A29E"/><Setter Property="TextWrapping" Value="Wrap"/><Setter Property="FontSize" Value="13"/></Style>
    <Style x:Key="Titulo" TargetType="TextBlock"><Setter Property="Foreground" Value="#F2F5F3"/><Setter Property="TextWrapping" Value="Wrap"/><Setter Property="FontSize" Value="24"/><Setter Property="FontWeight" Value="SemiBold"/></Style>
    <Style x:Key="Campo" TargetType="TextBlock"><Setter Property="Foreground" Value="#F2F5F3"/><Setter Property="FontWeight" Value="SemiBold"/><Setter Property="Margin" Value="0,18,0,6"/></Style>
    <Style TargetType="TextBox">
      <Setter Property="Foreground" Value="#F2F5F3"/><Setter Property="CaretBrush" Value="#47E382"/><Setter Property="FontSize" Value="16"/><Setter Property="SelectionBrush" Value="#47E382"/>
      <Setter Property="Template"><Setter.Value>
        <ControlTemplate TargetType="TextBox">
          <Border x:Name="Borde" Background="#101815" BorderBrush="#5F6D66" BorderThickness="1" CornerRadius="10" Padding="12,10"><ScrollViewer x:Name="PART_ContentHost"/></Border>
          <ControlTemplate.Triggers><Trigger Property="IsKeyboardFocused" Value="True"><Setter TargetName="Borde" Property="BorderBrush" Value="#47E382"/></Trigger></ControlTemplate.Triggers>
        </ControlTemplate></Setter.Value></Setter>
    </Style>
    <Style TargetType="Button">
      <Setter Property="Foreground" Value="#F2F5F3"/><Setter Property="Background" Value="#202A26"/><Setter Property="BorderBrush" Value="#38413D"/><Setter Property="FontWeight" Value="SemiBold"/>
      <Setter Property="Cursor" Value="Hand"/><Setter Property="Padding" Value="18,10"/><Setter Property="MinHeight" Value="44"/>
      <Setter Property="Template"><Setter.Value>
        <ControlTemplate TargetType="Button">
          <Border x:Name="Borde" Background="{TemplateBinding Background}" BorderBrush="{TemplateBinding BorderBrush}" BorderThickness="1" CornerRadius="10" Padding="{TemplateBinding Padding}">
            <ContentPresenter HorizontalAlignment="Center" VerticalAlignment="Center"/></Border>
          <ControlTemplate.Triggers>
            <Trigger Property="IsKeyboardFocused" Value="True"><Setter TargetName="Borde" Property="BorderBrush" Value="#F2F5F3"/></Trigger>
            <Trigger Property="IsMouseOver" Value="True"><Setter TargetName="Borde" Property="Opacity" Value="0.9"/></Trigger>
            <Trigger Property="IsEnabled" Value="False"><Setter TargetName="Borde" Property="Opacity" Value="0.45"/></Trigger>
          </ControlTemplate.Triggers>
        </ControlTemplate></Setter.Value></Setter>
    </Style>
    <Style x:Key="Verde" TargetType="Button" BasedOn="{StaticResource {x:Type Button}}"><Setter Property="Background" Value="#47E382"/><Setter Property="BorderBrush" Value="#47E382"/><Setter Property="Foreground" Value="#05170F"/></Style>
  </Window.Resources>
  <Border Background="#0A110E" Padding="28,24,28,26">
    <StackPanel>

      <StackPanel Name="Escribir">
        <TextBlock Style="{StaticResource Titulo}" Text="Mis datos de cobro"/>
        <TextBlock Style="{StaticResource Nota}" FontSize="14" Margin="0,6,0,0" Text="Es lo que ve quien va a pagar su mes. De aquí va a tu servidor, cifrado, y no pasa por ningún chat."/>
        <TextBlock Name="Ahora" Margin="0,16,0,0" Foreground="#C9D1CD" Text="Mirando lo que hay publicado…"/>

        <TextBlock Style="{StaticResource Campo}" Text="A nombre de quién"/>
        <TextBox Name="Titular" MaxLength="80"/>
        <TextBlock Style="{StaticResource Nota}" Margin="2,6,0,0" Text="Como aparece en Nequi o en tu banco."/>

        <TextBlock Style="{StaticResource Campo}" Text="Llave Bre-B"/>
        <TextBox Name="Llave" MaxLength="70"/>
        <TextBlock Style="{StaticResource Nota}" Margin="2,6,0,0" Text="Tu celular, tu cédula, tu correo o la que empieza por @."/>
        <TextBlock Name="Cuidado" Margin="2,8,0,0" FontSize="13" Foreground="#FF9D36" Visibility="Collapsed"/>

        <TextBlock Style="{StaticResource Campo}" Text="Imagen del QR de Nequi, si quieres ponerla"/>
        <DockPanel LastChildFill="True">
          <Border Name="Marco" DockPanel.Dock="Left" Background="#FFFFFF" CornerRadius="8" Padding="4" Margin="0,0,14,0" Visibility="Collapsed"><Image Name="Mini" Width="84" Height="84" Stretch="Uniform"/></Border>
          <StackPanel VerticalAlignment="Center">
            <TextBlock Name="QueImagen" Margin="0,0,0,8" Visibility="Collapsed"/>
            <WrapPanel><Button Name="Elegir" Content="Elegir imagen"/><Button Name="Quitar" Content="Quitar" Margin="10,0,0,0" Visibility="Collapsed"/></WrapPanel>
          </StackPanel>
        </DockPanel>

        <TextBlock Name="Falta" Margin="0,18,0,0" Foreground="#FF9D36" Visibility="Collapsed"/>
        <DockPanel Margin="0,24,0,0" LastChildFill="False">
          <Button Name="Seguir" DockPanel.Dock="Right" Style="{StaticResource Verde}" Content="Seguir" MinWidth="130" IsDefault="True"/>
          <Button Name="Cerrar1" DockPanel.Dock="Right" Content="Cerrar" Margin="0,0,10,0"/>
        </DockPanel>
      </StackPanel>

      <StackPanel Name="Revisar" Visibility="Collapsed">
        <TextBlock Style="{StaticResource Titulo}" Text="Compruébalo letra por letra"/>
        <TextBlock Style="{StaticResource Nota}" FontSize="14" Margin="0,6,0,18" Text="Si una letra está mal, la plata le llega a otra persona."/>
        <Border Background="#101815" BorderBrush="#252D2A" BorderThickness="1" CornerRadius="14" Padding="20,16">
          <StackPanel>
            <TextBlock Style="{StaticResource Nota}" Text="A nombre de"/>
            <TextBlock Name="VeTitular" FontSize="19" FontWeight="SemiBold" Margin="0,2,0,0"/>
            <StackPanel Name="VeLlaveTodo"><TextBlock Style="{StaticResource Nota}" Text="Llave Bre-B" Margin="0,14,0,0"/><TextBlock Name="VeLlave" FontFamily="Consolas" FontSize="25" FontWeight="Bold" Foreground="#47E382" Margin="0,2,0,0"/></StackPanel>
            <StackPanel Name="VeQrTodo"><TextBlock Style="{StaticResource Nota}" Text="QR de Nequi" Margin="0,14,0,6"/>
              <Border Name="VeMarco" Background="#FFFFFF" CornerRadius="8" Padding="6" HorizontalAlignment="Left"><Image Name="VeImagen" Width="150" Height="150" Stretch="Uniform"/></Border>
              <TextBlock Name="VeQrTexto" Visibility="Collapsed"/></StackPanel>
          </StackPanel>
        </Border>
        <TextBlock Name="ComoVa" Margin="0,18,0,0" Visibility="Collapsed"/>
        <DockPanel Margin="0,24,0,0" LastChildFill="False">
          <Button Name="Publicar" DockPanel.Dock="Right" Style="{StaticResource Verde}" Content="Está bien, publicar" MinWidth="180"/>
          <Button Name="Volver" DockPanel.Dock="Right" Content="Volver" Margin="0,0,10,0"/>
        </DockPanel>
      </StackPanel>

      <StackPanel Name="Listo" Visibility="Collapsed">
        <TextBlock Name="ListoTitulo" Style="{StaticResource Titulo}" Foreground="#47E382" Text="Publicado"/>
        <TextBlock Name="ListoTexto" Margin="0,10,0,0"/>
        <TextBlock Margin="0,12,0,0" Foreground="#C9D1CD" Text="Antes de abrir el registro, pide a alguien que te pague así un valor pequeño y mira que te llegue."/>
        <TextBlock Style="{StaticResource Nota}" Margin="0,12,0,0" Text="Te llega un aviso a Telegram cada vez que estos datos cambian. Si un día llega uno y no fuiste tú, díselo a Seguridad en ese momento."/>
        <DockPanel Margin="0,24,0,0" LastChildFill="False"><Button Name="Cerrar2" DockPanel.Dock="Right" Style="{StaticResource Verde}" Content="Cerrar" MinWidth="130"/></DockPanel>
      </StackPanel>

    </StackPanel>
  </Border>
</Window>
'@
$v = [Windows.Markup.XamlReader]::Load((New-Object System.Xml.XmlNodeReader $plano))
$c = @{}
foreach ($n in $plano.SelectNodes('//*[@Name]')) { $c[$n.Name] = $v.FindName($n.Name) }
$sin = [Windows.Visibility]::Collapsed; $con = [Windows.Visibility]::Visible
function Decir($donde, [string]$texto, [string]$color = '') {
  $donde.Text = $texto
  $donde.Visibility = $(if ($texto) { $con } else { $sin })
  if ($color) { $donde.Foreground = [Windows.Media.BrushConverter]::new().ConvertFromString($color) }
}
function Paso([string]$cual) { foreach ($p in 'Escribir', 'Revisar', 'Listo') { $c[$p].Visibility = $(if ($p -eq $cual) { $con } else { $sin }) } }

# --- la imagen ------------------------------------------------------------------------------------------------------------------------------------
# qr: $null no hay | 'same' la que ya está publicada | bytes, una nueva. Se vuelve a dibujar: sin nada de lo que una foto guarda por dentro (el lugar, la hora, el teléfono).
$script:qr = $null
function Leer-Imagen([string]$ruta) {
  $de = New-Object IO.MemoryStream (, [IO.File]::ReadAllBytes($ruta))
  $foto = [Windows.Media.Imaging.BitmapFrame]::Create($de, 'IgnoreColorProfile', 'OnLoad')
  $k = [Math]::Min(1, 1200 / [Math]::Max($foto.PixelWidth, $foto.PixelHeight))
  $limpia = New-Object Windows.Media.Imaging.TransformedBitmap $foto, (New-Object Windows.Media.ScaleTransform $k, $k)
  foreach ($como in 'PngBitmapEncoder', 'JpegBitmapEncoder') {
    $hace = New-Object "Windows.Media.Imaging.$como"
    if ($como -like 'Jpeg*') { $hace.QualityLevel = 90 }
    $hace.Frames.Add([Windows.Media.Imaging.BitmapFrame]::Create([Windows.Media.Imaging.BitmapSource]$limpia))
    $a = New-Object IO.MemoryStream
    $hace.Save($a)
    if ($a.Length -le 1900000) { return , $a.ToArray() }
  }
  throw 'grande'
}
function Ver-Imagen([byte[]]$b) {
  $i = New-Object Windows.Media.Imaging.BitmapImage
  $i.BeginInit(); $i.CacheOption = 'OnLoad'; $i.StreamSource = New-Object IO.MemoryStream (, $b); $i.EndInit()
  return $i
}
function Poner-Imagen($que) {
  $script:qr = $que
  $hay = $null -ne $que
  $c.Quitar.Visibility = $(if ($hay) { $con } else { $sin })
  $c.Elegir.Content = $(if ($hay) { 'Cambiar' } else { 'Elegir imagen' })
  if ($que -is [byte[]]) { $c.Mini.Source = Ver-Imagen $que; $c.Marco.Visibility = $con; Decir $c.QueImagen '' }
  else { $c.Marco.Visibility = $sin; Decir $c.QueImagen $(if ($hay) { 'Ya hay una imagen publicada.' } else { '' }) }
}

# --- el servidor ------------------------------------------------------------------------------------------------------------------------------------
$orden = 'predigolctl payment '
$script:trabajo = $null
$reloj = New-Object Windows.Threading.DispatcherTimer
$reloj.Interval = [TimeSpan]::FromMilliseconds(200)
function Pedir([string]$que, [string]$texto, [scriptblock]$luego) {
  $i = New-Object Diagnostics.ProcessStartInfo
  $i.FileName = "$env:SystemRoot\System32\OpenSSH\ssh.exe"
  $i.Arguments = '-T -o BatchMode=yes -o ConnectTimeout=20 predigol "' + $orden + $que + '"'
  $i.UseShellExecute = $false; $i.CreateNoWindow = $true
  $i.RedirectStandardInput = $true; $i.RedirectStandardOutput = $true; $i.RedirectStandardError = $true
  $i.StandardOutputEncoding = [Text.Encoding]::UTF8
  $b = [Text.Encoding]::UTF8.GetBytes($texto)
  $p = [Diagnostics.Process]::Start($i)
  $script:trabajo = @{ p = $p; manda = $p.StandardInput.BaseStream.WriteAsync($b, 0, $b.Length); cerrado = $false; linea = $p.StandardOutput.ReadLineAsync(); luego = $luego; desde = Get-Date }
  $reloj.Start()
}
$reloj.Add_Tick({
  $t = $script:trabajo
  if (-not $t.cerrado -and $t.manda.IsCompleted) { $t.cerrado = $true; try { $t.p.StandardInput.BaseStream.Close() } catch { } }
  if (-not $t.linea.IsCompleted -and ((Get-Date) - $t.desde).TotalSeconds -lt 120) { return }
  $reloj.Stop()
  $r = $null
  if ($t.linea.Status -eq 'RanToCompletion' -and $t.linea.Result) { try { $r = $t.linea.Result | ConvertFrom-Json } catch { } }
  & $t.luego $r
})
$sinServidor = 'No pude hablar con tu servidor. Mira que tengas internet e inténtalo otra vez.'

# --- los pasos --------------------------------------------------------------------------------------------------------------------------------------
function Mirar-Llave {
  $k = $c.Llave.Text -replace '\s', ''
  $que = if ($k -match '^(\+?57)?3\d{9}$') { 'Es un celular' } elseif ($k -match '^\d{6,11}$') { 'Parece una cédula' } elseif ($k -match '^[^@]+@[^@]+\.[^@]+$') { 'Es un correo' } else { '' }
  Decir $c.Cuidado $(if ($que) { "${que}: lo verá todo el que vaya a pagar. Si no quieres enseñarlo, usa una llave que empiece por @." } else { '' })
}
function Seguir {
  $t = ($c.Titular.Text -replace '\s+', ' ').Trim(); $k = $c.Llave.Text -replace '\s', ''
  $falta = if ($t.Length -lt 3 -or $t -notmatch '\p{L}{2}') { 'Falta a nombre de quién sale el pago.' }
    elseif (-not $k -and $null -eq $script:qr) { 'Falta por dónde te pagan: la llave, la imagen del QR o las dos.' }
    elseif ($k -and $k -notmatch '^[\p{L}\p{M}0-9@._+-]{4,60}$') { 'Eso no parece una llave Bre-B. Mira si sobra algún signo.' } else { '' }
  Decir $c.Falta $falta
  if ($falta) { return }
  $c.VeTitular.Text = $t; $c.VeLlave.Text = $k
  $c.VeLlaveTodo.Visibility = $(if ($k) { $con } else { $sin })
  $c.VeQrTodo.Visibility = $(if ($null -ne $script:qr) { $con } else { $sin })
  $nueva = $script:qr -is [byte[]]
  $c.VeMarco.Visibility = $(if ($nueva) { $con } else { $sin })
  if ($nueva) { $c.VeImagen.Source = Ver-Imagen $script:qr }
  Decir $c.VeQrTexto $(if ($nueva) { '' } else { 'La imagen que ya está publicada' })
  Decir $c.ComoVa ''
  $c.Publicar.IsEnabled = $true; $c.Volver.IsEnabled = $true
  Paso 'Revisar'
}
function Terminar($r) {
  if ($null -eq $r -or -not $r.ok) {
    Decir $c.ComoVa $(if ($null -eq $r) { $sinServidor } else { $r.why }) '#FF9D36'
    $c.Publicar.IsEnabled = $true; $c.Volver.IsEnabled = $true
    return
  }
  if ($r.same) { $c.ListoTitulo.Text = 'Ya estaba así' }
  $c.ListoTexto.Text = if (@($r.locks).Count) { 'Quedó guardado, pero los pagos siguen cerrados por otra cosa. Díselo a Seguridad.' } else { 'Quien entre a pagar ya ve estos datos.' }
  Paso 'Listo'
}
function Publicar {
  $c.Publicar.IsEnabled = $false; $c.Volver.IsEnabled = $false
  Decir $c.ComoVa 'Publicando…' '#C9D1CD'
  $imagen = if ($null -eq $script:qr) { 'null' } elseif ($script:qr -is [byte[]]) { '"' + [Convert]::ToBase64String($script:qr) + '"' } else { '"same"' }
  $k = $c.VeLlave.Text
  Pedir 'set' ('{"holder":' + (ConvertTo-Json $c.VeTitular.Text) + ',"breb_key":' + $(if ($k) { ConvertTo-Json $k } else { 'null' }) + ',"qr":' + $imagen + '}') { param($r) Terminar $r }
}

$c.Llave.Add_TextChanged({ Mirar-Llave })
$c.Elegir.Add_Click({
  $d = New-Object Microsoft.Win32.OpenFileDialog
  $d.Title = 'Elige la imagen de tu QR de Nequi'; $d.Filter = 'Imágenes|*.png;*.jpg;*.jpeg;*.webp;*.bmp'
  if (-not $d.ShowDialog($v)) { return }
  try { Poner-Imagen (Leer-Imagen $d.FileName); Decir $c.Falta '' } catch { Decir $c.Falta 'No pude abrir esa imagen. Prueba con una captura de pantalla del QR.' }
})
$c.Quitar.Add_Click({ Poner-Imagen $null })
$c.Seguir.Add_Click({ Seguir })
$c.Volver.Add_Click({ Paso 'Escribir' })
$c.Publicar.Add_Click({ Publicar })
$c.Cerrar1.Add_Click({ $v.Close() })
$c.Cerrar2.Add_Click({ $v.Close() })

if ($Foto) {
  function Retratar([string]$nombre) {
    $todo = $v.Content
    $todo.Measure((New-Object Windows.Size 524, ([double]::PositiveInfinity)))
    $todo.Arrange((New-Object Windows.Rect (New-Object Windows.Size 524, $todo.DesiredSize.Height)))
    $todo.UpdateLayout()
    $r = New-Object Windows.Media.Imaging.RenderTargetBitmap ([int](524 * 1.5)), ([int]($todo.ActualHeight * 1.5)), 144, 144, ([Windows.Media.PixelFormats]::Pbgra32)
    $r.Render($todo)
    $e = New-Object Windows.Media.Imaging.PngBitmapEncoder
    $e.Frames.Add([Windows.Media.Imaging.BitmapFrame]::Create([Windows.Media.Imaging.BitmapSource]$r))
    $f = [IO.File]::Create((Join-Path $Foto "$nombre.png")); $e.Save($f); $f.Close()
  }
  Decir $c.Ahora 'Todavía no hay nada publicado.'
  Retratar '1_vacio'
  $c.Titular.Text = 'Ana María Peña'; $c.Llave.Text = '300 123 4567'
  $muestra = Join-Path $Foto 'muestra.png'
  if (Test-Path $muestra) { Poner-Imagen (Leer-Imagen $muestra); [IO.File]::WriteAllBytes((Join-Path $Foto 'limpia.png'), $script:qr) }
  Retratar '2_escrito'
  $c.Llave.Text = '@AnaPeña25'; Seguir
  Retratar '3_revisar'
  $c.Titular.Text = ''; Paso 'Escribir'; Seguir
  Retratar '4_falta'
  Terminar ([pscustomobject]@{ ok = $true; same = $false; locks = @() })
  Retratar '5_listo'
  return
}

if ($Probar) {
  $script:pasos = New-Object Collections.Queue
  $script:pasos.Enqueue(@('show', ''))
  $script:pasos.Enqueue(@('set', '{"holder":"","breb_key":"@prueba","qr":null}'))
  $script:pasos.Enqueue(@('set', ('{"holder":"Prueba","breb_key":"@prueba","qr":"' + [Convert]::ToBase64String((New-Object byte[] 1900000)) + '"}')))
  $script:pasos.Enqueue(@('show', ''))
  function Otro {
    if (-not $script:pasos.Count) { [Windows.Threading.Dispatcher]::CurrentDispatcher.InvokeShutdown(); return }
    $script:q = $script:pasos.Dequeue(); $script:desde = Get-Date
    Pedir $script:q[0] $script:q[1] { param($r) Write-Output ('{0} en {1:n1} s: {2}' -f $script:q[0], ((Get-Date) - $script:desde).TotalSeconds, ($r | ConvertTo-Json -Compress)) | Out-Host; Otro }
  }
  Otro
  [Windows.Threading.Dispatcher]::Run()
  return
}

$v.Add_ContentRendered({
  $c.Titular.Focus() | Out-Null
  Pedir 'show' '' {
    param($r)
    if ($null -eq $r -or $r.ok -eq $false) { Decir $c.Ahora $sinServidor '#FF9D36'; return }
    if (-not $r.holder) { Decir $c.Ahora 'Todavía no hay nada publicado.'; return }
    Decir $c.Ahora 'Esto es lo que está publicado ahora.'
    if (-not $c.Titular.Text) { $c.Titular.Text = $r.holder }
    if (-not $c.Llave.Text -and $r.breb_key) { $c.Llave.Text = $r.breb_key }
    if ($null -eq $script:qr -and $r.qr) { Poner-Imagen 'same' }
  }
})
$v.ShowDialog() | Out-Null
