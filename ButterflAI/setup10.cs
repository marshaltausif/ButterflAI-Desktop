using System;
using System.Windows.Forms;
using System.Security.Cryptography;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Diagnostics;
using System.Net;
using System.Text;
[assembly: AssemblyTitle("ButterflAI Studio Setup")]
[assembly: AssemblyVersion("1.0.0.0")]
class Setup {
 static string[][] packages=new string[][]{/*PINS*/};
 static void Extract(Stream source,string root){
  string dir=Path.GetFullPath(root)+Path.DirectorySeparatorChar;
  using(var z=new ZipArchive(source,ZipArchiveMode.Read)){
   foreach(var f in z.Entries){
    var dest=Path.GetFullPath(Path.Combine(root,f.FullName));
    if(!dest.StartsWith(dir,StringComparison.OrdinalIgnoreCase))throw new Exception("Unsafe archive path");
    if(f.Name.Length==0)continue;
    Directory.CreateDirectory(Path.GetDirectoryName(dest));
    f.ExtractToFile(dest,false);
   }
  }
 }
 static string Hash(string path){
  using(var sha=SHA256.Create())using(var f=File.OpenRead(path))return BitConverter.ToString(sha.ComputeHash(f)).Replace("-","").ToLowerInvariant();
 }
 [STAThread] static int Main(string[] args){
  bool test=args.Length==1 && args[0]=="--check-package";
  string title="ButterflAI Studio 1.0 RC";
  string root=test?Path.Combine(Environment.CurrentDirectory,"test-"+Guid.NewGuid().ToString("N")):Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"Programs","ButterflAI Studio","1.0-"+DateTime.Now.ToString("yyyyMMddHHmmss"));
  try{
   Application.EnableVisualStyles();
   if(!test && MessageBox.Show("Install ButterflAI for this user and create a Desktop shortcut?\n\nDownloads 136 MB of verified packages from Python.org, PyPI and the openEMS project. Allow 2 GB of disk space. FreeCAD and AI providers are optional separate installations.\n\n"+root,title,MessageBoxButtons.OKCancel)!=DialogResult.OK)return 1;
   if(Directory.Exists(root))throw new Exception("Installation folder already exists.");
   Directory.CreateDirectory(root);
   ServicePointManager.SecurityProtocol=SecurityProtocolType.Tls12;
   using(var ui=new Form()){
    ui.Text=title;ui.Width=510;ui.Height=150;ui.StartPosition=FormStartPosition.CenterScreen;ui.ControlBox=false;
    var label=new Label{Left=24,Top=24,Width=450,Height=44};var bar=new ProgressBar{Left=24,Top=74,Width=440,Maximum=6};
    ui.Controls.Add(label);ui.Controls.Add(bar);
    if(!test)ui.Show();
    foreach(var a in packages){
     var file=Path.GetFileName(a[0]);
     label.Text="Preparing "+file;ui.Refresh();Application.DoEvents();
     string tmp=test?Path.Combine(Environment.CurrentDirectory,"pins10",file):Path.Combine(root,file);
     if(!test)using(var client=new WebClient()){
      var task=client.DownloadFileTaskAsync(new Uri(a[0]),tmp);
      while(!task.IsCompleted){Application.DoEvents();System.Threading.Thread.Sleep(75);}
      task.GetAwaiter().GetResult();
     }
     if(Hash(tmp)!=a[1])throw new Exception("Checksum mismatch on "+file);
     using(var stream=File.OpenRead(tmp))Extract(stream,Path.Combine(root,a[2]));
     if(!test)File.Delete(tmp);
     bar.Value++;
    }
    label.Text="Installing ButterflAI and checking the solver";ui.Refresh();
    Extract(Assembly.GetExecutingAssembly().GetManifestResourceStream("app"),root);
    File.WriteAllText(Path.Combine(root,@"runtime\python312._pth"),"python312.zip\r\n.\r\nLib\\site-packages\r\n..\\ButterflAI\r\nimport site\r\n",Encoding.ASCII);
    string wd=Path.Combine(root,"ButterflAI"),python=Path.Combine(root,@"runtime\pythonw.exe");
    var check=new ProcessStartInfo(python,"-c \"import studio,design_service,numpy,scipy.sparse,h5py,nativecheck,subprocess,rf_network,modes; assert studio.EXE;subprocess.run([studio.EXE,'--help'],timeout=20,creationflags=subprocess.CREATE_NO_WINDOW)\""){UseShellExecute=false,CreateNoWindow=true,WorkingDirectory=wd};
    using(var testRun=Process.Start(check)){if(!testRun.WaitForExit(45000)||testRun.ExitCode!=0)throw new Exception("Runtime self-check failed.");}
    if(test){File.WriteAllText("checked10.txt",root);return 0;}
    dynamic shell=Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
    string desktop=Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory);
    string lnk=Path.Combine(desktop,"ButterflAI Studio 1.0.lnk");
    if(File.Exists(lnk))lnk=Path.Combine(desktop,"ButterflAI Studio "+DateTime.Now.ToString("yyyyMMddHHmmss")+".lnk");
    dynamic link=shell.CreateShortcut(lnk);
    link.TargetPath=python;link.Arguments="\""+Path.Combine(wd,"start_windows.py")+"\"";link.WorkingDirectory=wd;link.IconLocation=Path.Combine(wd,"ButterflAI.ico")+",0";link.Save();
    bar.Value=6;ui.Hide();
    MessageBox.Show("Installed. Launch using "+lnk,title);return 0;
   }
  }catch(Exception e){
   if(test)File.WriteAllText("checkfailure.txt",e.ToString());
   else MessageBox.Show(e.Message+"\n\nNo existing project was changed. Check "+root,title);
   return 2;
  }
 }
}
