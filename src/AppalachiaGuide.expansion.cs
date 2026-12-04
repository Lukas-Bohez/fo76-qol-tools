using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Threading;
using System.Web.Script.Serialization;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Markup;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using System.Windows.Shapes;

namespace AppalachiaGuide
{
 internal static class Program
 {
  internal static Stream Resource(string name)
  {
   var stream=Assembly.GetExecutingAssembly().GetManifestResourceStream(name);
   if(stream==null) throw new InvalidDataException("Missing resource " + name);
   return stream;
  }

  private static void RunWindow(Application app,GuideWindow guide)
  {
   const string signalName=@"Local\AppalachiaGuide.Show";
   bool first;
   using(var mutex=new Mutex(true,@"Local\AppalachiaGuide.Instance",out first))
   using(var signal=new EventWaitHandle(false,EventResetMode.AutoReset,signalName))
   {
    if(!first)
    {
     signal.Set();
     return;
    }
    var listener=ThreadPool.RegisterWaitForSingleObject(signal,(state,timedOut)=>{
     var dispatcher=guide.Window.Dispatcher;
     if(!dispatcher.HasShutdownStarted) dispatcher.BeginInvoke(new Action(guide.Show));
    },null,Timeout.Infinite,false);
    guide.RegisterMinimapKey();
    try { app.Run(guide.Window); }
    finally { listener.Unregister(null); }
   }
  }
  [STAThread]
  private static void Main(string[] args)
  {
   string result=args.Length==2 && args[0]=="--verify" ? args[1] : null;
   try
   {
    var app=new Application();
    var guide=new GuideWindow(result==null?null:result+".jar-progress.json");
    if(args.Length==3 && args[0]=="--ui-snapshot")
    { new GuideWindow(args[1]+".jar.json").Snapshot(args[1],args[2]); return; }
    if(args.Length>=2 && args[0]=="--shop-snapshot") { new ShopWindow().Snapshot(args[1],args.Length>2?args[2]:"salt, pepper",true); return; }
    if(result!=null)
    {
     File.WriteAllText(result,guide.Verify());
     return;
    }
    RunWindow(app,guide);

   }
   catch(Exception failure)
   {
    if(result!=null) File.WriteAllText(result,"ERROR: " + failure);
    else MessageBox.Show(failure.Message,"Appalachia Guide",MessageBoxButton.OK,MessageBoxImage.Error);
   }
  }
 }

 public class Landmark
 {
  public string Name { get; set; }
  public double X { get; set; }
  public double Y { get; set; }
 }

 public class Stop : Landmark
 {
  public string Label { get; set; }
  public string Detail { get; set; }
  public int Count { get; set; }
  public string Display { get { return Count == 0 ? Label : Label + "  -  " + Count + " reported"; } }
 }

 public class Target
 {
  public string Id { get; set; }
  public string Name { get; set; }
  public string Kind { get; set; }
  public string Guide { get; set; }
  public string Atlas { get; set; }
  public string Source { get; set; }
  public List<Stop> Stops { get; set; }
  public string Display { get { return Name + "  -  " + Kind; } }
 }

 public class MapRegion : Landmark
 {
  public double Size { get; set; }
 }

 public class GuideData
 {
  public List<Target> Targets { get; set; }
  public List<Landmark> Landmarks { get; set; }
  public MapRegion SkylineMap { get; set; }
 }

 internal sealed partial class GuideWindow
 {
  private const double CanvasSize=660;
  private const double CoordinateSize=4096;
  private const string JarTarget="skylinejars";
  private readonly GuideData data;
  private readonly string jarProgress;
  private readonly Image baseMap;
  private readonly Stopwatch westTekClock=new Stopwatch();
  private readonly System.Windows.Threading.DispatcherTimer westTekTicker=new System.Windows.Threading.DispatcherTimer();
  private readonly Button westTekTimer;
  private readonly BitmapSource fullMap,skylineMap;
  private bool jarProgressError;
  private readonly TextBox query;
  private readonly ListBox targets,stops;
  private readonly ComboBox origin;
  private readonly Canvas dots;
  private readonly TextBlock heading,guide,atlas,stopTitle,stopDetail,mapStatus;
  private readonly Button checkedButton,cameraButton,resetButton,copyButton,modeButton;
  private readonly Dictionary<string,HashSet<string>> visited=new Dictionary<string,HashSet<string>>();
  private bool repair,cameraPhotos,compact,updating;
  private Target selected;
  public Window Window { get; private set; }

  internal GuideWindow(string progressPath)
  {
   jarProgress=progressPath ?? System.IO.Path.Combine(
      Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments),
      "My Games","Fallout 76","Appalachia Jar Progress.json");
   using(var stream=Program.Resource("GuideData"))
   using(var reader=new StreamReader(stream))
    data=new JavaScriptSerializer().Deserialize<GuideData>(reader.ReadToEnd());
   using(var stream=Program.Resource("GuideLayout")) Window=(Window)XamlReader.Load(stream);
   Window.Height=Math.Max(Window.MinHeight,Math.Min(745,SystemParameters.WorkArea.Height-20));
   query=Get<TextBox>("Query");
   targets=Get<ListBox>("Targets");
   origin=Get<ComboBox>("Origin");
   stops=Get<ListBox>("Stops");
   dots=Get<Canvas>("MapDots");
   heading=Get<TextBlock>("CurrentHeading");
   guide=Get<TextBlock>("CurrentGuide");
   atlas=Get<TextBlock>("AtlasHint");
   stopTitle=Get<TextBlock>("StopTitle");
   stopDetail=Get<TextBlock>("StopDetail");
   mapStatus=Get<TextBlock>("MapStatus");
   checkedButton=Get<Button>("Checked");
   cameraButton=Get<Button>("CameraStep");
   resetButton=Get<Button>("Reset");
   copyButton=Get<Button>("CopyName");
   modeButton=Get<Button>("ModeButton");
   westTekTimer=Get<Button>("WestTekTimer");

   baseMap=Get<Image>("BaseMap");
   fullMap=LoadImage("GuideMap");
   skylineMap=LoadImage("SkylineMap");
   LoadJarProgress();
   LoadCompanion(progressPath);

   var landmarks=new List<Landmark> { new Landmark { Name="Choose your location" } };
   landmarks.AddRange(data.Landmarks);
   origin.ItemsSource=landmarks;
   origin.SelectedIndex=0;
   Bind();
   BindCompanion();
   selected=data.Targets.First(x => x.Id=="eggs");
   RefreshTargets();
  }

  private static BitmapSource LoadImage(string resource)
  {
   using(var stream=Program.Resource(resource))
   {
    var image=new BitmapImage();
    image.BeginInit();
    image.CacheOption=BitmapCacheOption.OnLoad;
    image.StreamSource=stream;
    image.EndInit();
    image.Freeze();
    return image;
   }
  }

  private T Get<T>(string name) where T:class { return (T)Window.FindName(name); }
  private void Bind()
  {
   query.TextChanged+=(sender,args)=>RefreshTargets();
   targets.SelectionChanged+=(sender,args)=>{
    if(updating) return;
    selected=targets.SelectedItem as Target;
    repair=false;
    cameraPhotos=false;
    RefreshStops();
   };
   origin.SelectionChanged+=(sender,args)=>{ if(!updating) RefreshStops(); };
   stops.SelectionChanged+=(sender,args)=>{ if(!updating) UpdateStop(); };
   checkedButton.Click+=(sender,args)=>MarkCurrentChecked();
   cameraButton.Click+=(sender,args)=>ToggleCameraStage();
   Get<Button>("CameraBack").Click+=(sender,args)=>{
    repair=cameraPhotos;
    cameraPhotos=false;
    RefreshStops();
   };
   resetButton.Click+=(sender,args)=>ResetStops();
   Get<Button>("SyncArchives").Click+=(sender,args)=>{
    string result;
    try { result=PatchArchives.Sync(); }
    catch(InvalidDataException failure) { result=failure.Message; }
    catch(IOException failure) { result=failure.Message; }
    catch(UnauthorizedAccessException failure) { result=failure.Message; }
    MessageBox.Show(Window,result,"Sync patch archives",MessageBoxButton.OK,MessageBoxImage.Information);
   };
   Get<Button>("CameraShortcut").Click+=(sender,args)=>OpenCameraGuide();
   Get<Button>("ShopShortcut").Click+=(sender,args)=>OpenShops();
   Get<Button>("GlassShortcut").Click+=(sender,args)=>query.Text="glass beakers";
   Get<Button>("SkylineShortcut").Click+=(sender,args)=>query.Text="brain in a jar";
   Get<Button>("PetsShortcut").Click+=(sender,args)=>{
    query.Text="world pets";
    targets.SelectedItem=data.Targets.First(target=>target.Id=="worldpets");
   };
   copyButton.Click+=(sender,args)=>{
    var stop=stops.SelectedItem as Stop;
    if(stop==null) return;
    try { Clipboard.SetText(stop.Label); mapStatus.Text="Copied " + stop.Label; }
    catch(System.Runtime.InteropServices.ExternalException) { mapStatus.Text="Clipboard busy. Try again."; }
   };
   westTekTimer.Click+=(sender,args)=>StartWestTekTimer();
   westTekTicker.Interval=TimeSpan.FromMilliseconds(250);
   westTekTicker.Tick+=(sender,args)=>UpdateWestTekTimer();
   modeButton.Click+=(sender,args)=>ToggleCompact();
   var pin=Get<CheckBox>("PinWindow");
   pin.Checked+=(sender,args)=>Window.Topmost=true;
   pin.Unchecked+=(sender,args)=>Window.Topmost=false;
   Get<Button>("OpenSource").Click+=(sender,args)=>{ if(selected!=null) Open(selected.Source); };
   Get<Button>("ChallengeFinder").Click+=(sender,args)=>Open(System.IO.Path.Combine(
      Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments), "My Games", "Fallout 76", "Fallout 76 Challenge Finder.html"));
   Window.ContentRendered+=(sender,args)=>{
    if(stops.SelectedItem!=null) stops.ScrollIntoView(stops.SelectedItem);
    Get<ScrollViewer>("FinderScroll").ScrollToTop();
   };
   Window.PreviewKeyDown+=(sender,args)=>{
    if(args.Key==Key.Escape && !origin.IsDropDownOpen) { Window.Hide(); args.Handled=true; }
   };
  }

  private void Open(string source)
  {
   if(String.IsNullOrWhiteSpace(source)) return;
   try { Process.Start(new ProcessStartInfo(source){UseShellExecute=true}); }
   catch(System.ComponentModel.Win32Exception) { mapStatus.Text="Could not open this link or file."; }
  }

  internal void Show()
  {
   if(!Window.IsVisible) Window.Show();
   if(Window.WindowState==WindowState.Minimized) Window.WindowState=WindowState.Normal;
   Window.Activate();
   query.Focus();
  }

  private void StartWestTekTimer()
  {
   westTekClock.Restart();
   westTekTicker.Start();
   UpdateWestTekTimer();
  }

  private void UpdateWestTekTimer()
  {
   int seconds=Math.Max(0,60-(int)westTekClock.Elapsed.TotalSeconds);
   if(seconds>0)
   {
    westTekTimer.IsEnabled=false;
    westTekTimer.Content="West Tek reset · "+seconds+" s";
    return;
   }
   westTekTicker.Stop();
   westTekClock.Stop();
   westTekTimer.IsEnabled=true;
   westTekTimer.Content="Reset interval reached · start again";
   System.Media.SystemSounds.Asterisk.Play();
  }

  private ShopWindow shops;

  private void OpenShops()
  {
   if(shops==null)
   {
    shops=new ShopWindow();
    shops.Window.Closed+=(sender,args)=>shops=null;
    shops.ShowOnMap=ShowPlace;
    shops.Window.Show();
   }
   shops.Window.Topmost=Window.Topmost;
   if(shops.Window.WindowState==WindowState.Minimized) shops.Window.WindowState=WindowState.Normal;
   shops.Window.Activate();
  }

  private void ToggleCompact()
  {
   compact=!compact;
   Get<Border>("MapPane").Visibility=compact?Visibility.Collapsed:Visibility.Visible;
   Get<ColumnDefinition>("FinderColumn").Width=compact?new GridLength(1,GridUnitType.Star):new GridLength(405);
   Get<ColumnDefinition>("MapColumn").Width=compact?new GridLength(0):new GridLength(1,GridUnitType.Star);
   Window.Width=compact?455:1100;
   modeButton.Content=compact?"Show map":"Compact";
  }

  private void RefreshTargets()
  {
   var terms=query.Text.Split(new[]{' ','-'},StringSplitOptions.RemoveEmptyEntries);
   var matches=data.Targets.Where(t=>terms.All(term=>(t.Name+" "+t.Kind+" "+t.Id).IndexOf(term,StringComparison.OrdinalIgnoreCase)>=0)).ToList();
   updating=true;
   targets.ItemsSource=matches;
   var next=matches.Contains(selected)?selected:matches.FirstOrDefault();
   if(next!=selected) { repair=false; cameraPhotos=false; }
   selected=next;
   targets.SelectedItem=selected;
   updating=false;
   RefreshStops();
  }

  private bool IsJarRoute { get { return selected!=null && selected.Id==JarTarget; } }

  private void LoadJarProgress()
  {
   try
   {
    if(!File.Exists(jarProgress)) return;
    var checkoffs=new JavaScriptSerializer().Deserialize<string[]>(File.ReadAllText(jarProgress)) ?? new string[0];
    var known=new HashSet<string>(data.Targets.First(t=>t.Id==JarTarget).Stops.Select(s=>s.Name));
    visited[JarTarget]=new HashSet<string>(checkoffs.Where(known.Contains),StringComparer.OrdinalIgnoreCase);
   }
   catch(IOException) { jarProgressError=true; }
   catch(UnauthorizedAccessException) { jarProgressError=true; }
   catch(ArgumentException) { jarProgressError=true; }
   catch(InvalidOperationException) { jarProgressError=true; }
  }

  private void SaveJarProgress()
  {
   try
   {
    string temp=jarProgress+".pending";
    File.WriteAllText(temp,new JavaScriptSerializer().Serialize(CheckedStops().OrderBy(id=>id).ToArray()));
    if(File.Exists(jarProgress)) File.Replace(temp,jarProgress,null);
    else File.Move(temp,jarProgress);
    jarProgressError=false;
   }
   catch(IOException) { jarProgressError=true; }
   catch(UnauthorizedAccessException) { jarProgressError=true; }
  }

  private void ResetStops()
  {
   if(selected==null) return;
   if(IsJarRoute && MessageBox.Show(Window,"Clear the saved jar progress on this PC?","Reset jar route",
       MessageBoxButton.YesNo,MessageBoxImage.Question)!=MessageBoxResult.Yes) return;
   visited.Remove(ProgressId);
   if(IsJarRoute) SaveJarProgress();
   RefreshStops();
  }

  private string ProgressId { get { return selected.Id+(cameraPhotos?"-photos":repair?"-bench":""); } }

  private HashSet<string> CheckedStops()
  {
   HashSet<string> checks;
   return visited.TryGetValue(ProgressId,out checks)?checks:new HashSet<string>(StringComparer.OrdinalIgnoreCase);
  }

  private static double DistanceSquared(Landmark a,Landmark b)
  {
   double x=a.X-b.X,y=a.Y-b.Y;
   return x*x+y*y;
  }

  private Landmark SelectedOrigin()
  {
   return origin.SelectedIndex>0?origin.SelectedItem as Landmark:null;
  }

  private void SetOrigin(Landmark here)
  {
   var match=data.Landmarks.FirstOrDefault(l=>String.Equals(l.Name,here.Name,StringComparison.OrdinalIgnoreCase));
   var prior=updating;
   updating=true;
   if(match!=null) origin.SelectedItem=match;
   else
   {
    var landmarks=origin.ItemsSource as List<Landmark>;
    match=landmarks.FirstOrDefault(l=>String.Equals(l.Name,here.Name,StringComparison.OrdinalIgnoreCase));
    if(match==null)
    {
     landmarks.Add(here);
     origin.Items.Refresh();
     match=here;
    }
    origin.SelectedItem=match;
   }
   updating=prior;
  }

  private void RefreshStops()
  {
   var camera=selected!=null && selected.Id=="camera";
   var routeTarget=camera && cameraPhotos?data.Targets.First(t=>t.Id=="bucketphotos"):
       repair && camera?data.Targets.First(t=>t.Id=="bench"):selected;
   heading.Text=routeTarget==null?"No matching targets":routeTarget.Name;
   guide.Text=routeTarget==null?"Try a shorter name such as egg, camera or mutant.":routeTarget.Guide;
   if(camera && repair)
   {
    heading.Text="2. Repair the camera and craft film";
    guide.Text="Use a Tinker's Workbench. Camera: broken ProSnap, 3 adhesive, 5 aluminum, 2 glass, 5 silver and 3 spring. Film: 3 adhesive, 5 crystal, 5 plastic and 5 silver. Use Whitespring Mall > Artisans' Corner if the nearest bench is unavailable.";
   }
   if(camera && cameraPhotos) heading.Text="3. Photograph the Bucket List";
   if(camera && !repair && !cameraPhotos) heading.Text="1. Find the tourist's camera";
   atlas.Text=routeTarget==null?"":routeTarget.Atlas;
   cameraButton.Visibility=camera?Visibility.Visible:Visibility.Collapsed;
   cameraButton.Content=cameraPhotos?"Restart camera guide":repair?"Camera repaired · photo stops":"Found camera · find a bench";
   Get<Button>("CameraBack").Visibility=camera && (repair || cameraPhotos)?Visibility.Visible:Visibility.Collapsed;
   Get<Button>("OpenSource").IsEnabled=selected!=null && !String.IsNullOrWhiteSpace(selected.Source);
   var checks=selected==null?new HashSet<string>():CheckedStops();
   if(IsJarRoute)
   {
    atlas.Text=checks.Count+" / "+routeTarget.Stops.Count+" collected · "+routeTarget.Atlas;
    if(SelectedOrigin()==null) SetOrigin(data.Landmarks.First(l=>l.Name=="The Trading Post"));
   }
   Get<StackPanel>("RoutePanel").Visibility=routeTarget!=null && routeTarget.Stops.Count==0
       ?Visibility.Collapsed:Visibility.Visible;
   baseMap.Source=IsJarRoute?skylineMap:fullMap;
   westTekTimer.Visibility=selected!=null && selected.Id=="westtek"?Visibility.Visible:Visibility.Collapsed;
   var route=routeTarget==null?new List<Stop>():routeTarget.Stops.Where(s=>!checks.Contains(s.Name)).ToList();
   var from=SelectedOrigin();
   if(from!=null) route=route.OrderBy(s=>DistanceSquared(s,from)).ToList();
   updating=true;
   stops.ItemsSource=route;
   stops.SelectedIndex=route.Count>0?0:-1;
   updating=false;
   if(stops.SelectedItem!=null) stops.ScrollIntoView(stops.SelectedItem);
   resetButton.IsEnabled=checks.Count>0;
   UpdateStop();
  }
  private void UpdateStop()
  {
   var stop=stops.SelectedItem as Stop;
   checkedButton.IsEnabled=stop!=null;
   copyButton.IsEnabled=stop!=null;
   cameraButton.IsEnabled=selected!=null && selected.Id=="camera";
   stopTitle.Text=stop!=null?stop.Display:selected==null||selected.Stops.Count==0?"":"All known stops checked";
   stopDetail.Text=stop!=null?stop.Detail+NotesFor(stop):"";
   mapStatus.Text=IsJarRoute && jarProgressError?"Could not save jar progress.": 
      IsJarRoute?"Gold is the selected jar. Click a pin to select it.":
      "Gold is the selected stop. Blue is you or your landmark. Right-click the map to set where you are.";
   RefreshDots();
   RefreshMinimap();
  }

  private void MarkCurrentChecked()
  {
   var stop=stops.SelectedItem as Stop;
   if(stop==null) return;
   var checks=CheckedStops();
   checks.Add(stop.Name);
   visited[ProgressId]=checks;
   if(IsJarRoute) SaveJarProgress();
   SetOrigin(stop);
   RefreshStops();
  }

  private void OpenCameraGuide()
  {
   query.Text="prosnap";
   targets.SelectedItem=data.Targets.First(target=>target.Id=="camera");
   repair=false;
   cameraPhotos=false;
   RefreshStops();
  }

  private void ToggleCameraStage()
  {
   if(selected==null || selected.Id!="camera") return;
   if(cameraPhotos)
   {
    OpenCameraGuide();
    return;
   }
   var here=stops.SelectedItem as Stop;
   if(here!=null) SetOrigin(here);
   if(repair)
   {
    repair=false;
    cameraPhotos=true;
   }
   else repair=true;
   RefreshStops();
  }

  private void RefreshDots()
  {
   dots.Children.Clear();
   if(selected==null||stops.ItemsSource==null) return;
   var from=SelectedOrigin();
   if(from!=null) AddDot(from,"#9BD8FF",14,null);
   var active=stops.SelectedItem as Stop;
   foreach(var stop in stops.Items.Cast<Stop>().Where(s=>s!=active))
    AddDot(stop,"#A2E3BD",IsJarRoute?8:11,stop);
   if(active!=null) AddDot(active,"#FFD98B",IsJarRoute?17:20,active);
  }

  private void AddDot(Landmark marker,string color,double size,Stop choice)
  {
   var region=data.SkylineMap;
   double x=IsJarRoute?(marker.X-region.X)/region.Size:marker.X/CoordinateSize;
   double y=IsJarRoute?(marker.Y-region.Y)/region.Size:marker.Y/CoordinateSize;
   if(x<0||x>1||y<0||y>1) return;
   var dot=new Ellipse{
    Width=size,Height=size,
    Fill=new SolidColorBrush((Color)ColorConverter.ConvertFromString(color)),
    Stroke=new SolidColorBrush(Color.FromRgb(14,24,18)),StrokeThickness=2,
    ToolTip=choice==null?marker.Name:choice.Label,Cursor=choice==null?Cursors.Arrow:Cursors.Hand
   };
   Canvas.SetLeft(dot,x*CanvasSize-size/2);
   Canvas.SetTop(dot,y*CanvasSize-size/2);
   if(choice!=null) dot.MouseLeftButtonUp+=(sender,args)=>{
    stops.SelectedItem=choice;
    stops.ScrollIntoView(choice);
   };
   dots.Children.Add(dot);
  }

  internal string Verify()
  {
   if(selected.Id!="eggs"||stops.Items.Count!=6) throw new Exception("Initial egg stops");
   var first=(Stop)stops.SelectedItem;
   MarkCurrentChecked();
   if(stops.Items.Count!=5||((Stop)stops.SelectedItem).Name==first.Name) throw new Exception("Next egg stop");
   query.Text="prosnap";
   if(selected==null||selected.Id!="camera"||stops.Items.Count!=14) throw new Exception("Camera search");
   stops.SelectedItem=selected.Stops.First(s=>s.Name=="Point Pleasant");
   ToggleCameraStage();
   if(!repair||stops.Items.Count<40||SelectedOrigin().Name!="Point Pleasant") throw new Exception("Camera repair route");
   var bench=(Stop)stops.SelectedItem;
   if(stops.Items.Cast<Stop>().Any(s=>DistanceSquared(s,SelectedOrigin())<DistanceSquared(bench,SelectedOrigin())))
    throw new Exception("Nearest bench ordering");
   ToggleCameraStage();
   if(repair||!cameraPhotos||stops.Items.Count!=7) throw new Exception("Bucket List photo route");
   query.Text="glass beakers";
   if(selected==null||selected.Id!="glass"||stops.Items.Count!=4) throw new Exception("Glass search route");
   OpenCameraGuide();
   if(selected.Id!="camera"||cameraPhotos||repair) throw new Exception("Camera shortcut reset");
   query.Text="snallygaster";
   if(selected==null||selected.Id!="snallygasters"||stops.Items.Count<2||repair) throw new Exception("Enemy search");
   query.Text="--!zzz-unknown!--";
   if(selected!=null||stops.Items.Count!=0) throw new Exception("Empty route");
   ToggleCompact();
   if(Get<Border>("MapPane").Visibility!=Visibility.Collapsed) throw new Exception("Compact mode");
   query.Text="brain in a jar";
   if(!IsJarRoute||stops.Items.Count!=150||baseMap.Source!=skylineMap)
    throw new Exception("Skyline route and zoomed map");
   var jar=(Stop)stops.SelectedItem;
   MarkCurrentChecked();
   if(stops.Items.Count!=149||jarProgressError) throw new Exception("Jar check-off");
   visited.Remove(JarTarget);
   LoadJarProgress();
   if(!CheckedStops().Contains(jar.Name)) throw new Exception("Jar persistence");
   query.Text="world pets quick start";
   if(selected==null||selected.Id!="worldpets"||Get<StackPanel>("RoutePanel").Visibility!=Visibility.Collapsed)
    throw new Exception("Pet instructions");
   query.Text="bobby pins";
   if(selected==null||selected.Id!="quickloot") throw new Exception("Loot controls search");
   query.Text="born survivor";
   if(selected==null||selected.Id!="bornsurvivor") throw new Exception("Healing tips search");
   query.Text="west tek";
   if(selected==null||selected.Id!="westtek"||stops.Items.Count!=1||
       westTekTimer.Visibility!=Visibility.Visible) throw new Exception("West Tek route");
   StartWestTekTimer();
   if(!westTekTicker.IsEnabled||westTekTimer.IsEnabled) throw new Exception("West Tek timer");
   westTekTicker.Stop();
   westTekClock.Stop();
   var merged=PatchArchives.Merge("sResourceArchive2List = SeventySix - A.ba2, SeventySix - B.ba2", 
       "[Archive]\nsResourceArchive2List=SeventySix - Old.ba2, UniMap.ba2, AppalachiaQuests.ba2\n[MapMenu]");
   if(merged!="[Archive]\nsResourceArchive2List=SeventySix - A.ba2, SeventySix - B.ba2, UniMap.ba2, AppalachiaQuests.ba2\n[MapMenu]")
    throw new Exception("Archive sync must preserve custom archive order and other INI sections");
   var finder=new ShopWindow();
   return finder.Verify()+VerifyCompanion()+"; existing routes, three camera stages, glass, enemy search, compact mode, 150 jars, regional map, saved checkoffs and pet guide";
  }
 }
}
