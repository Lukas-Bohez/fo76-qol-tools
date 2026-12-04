using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;
using System.Text.RegularExpressions;
using System.Web.Script.Serialization;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Interop;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using System.Windows.Threading;
using System.Windows.Shapes;

// Following a challenge, noting unclear things, and the minimap.
namespace AppalachiaGuide
{
 public class SpawnSet
 {
  public string Id { get; set; }
  public string Name { get; set; }
  public List<Stop> Stops { get; set; }
 }

 public class ChallengeData
 {
  public List<Challenge> Challenges { get; set; }
  public List<SpawnSet> Spawns { get; set; }
  public double MetersPerUnit { get; set; }
 }

 public class Challenge
 {
  public string Name { get; set; }
  public string Kind { get; set; }
  public int Count { get; set; }
  public bool Done { get; set; }
  public string Title
  {
   get { return (Kind=="Daily"?"Dag · ":Kind=="Weekly"?"Week · ":"")+Name+(Count>1?"  (×"+Count+")":""); }
  }
  public override string ToString() { return (Done?"✓ ":"○ ")+Title; }
 }

 public class Followed
 {
  public List<Challenge> Items { get; set; }
  public int Selected { get; set; }
 }

 public class Note
 {
  public string Time { get; set; }
  public string Challenge { get; set; }
  public string TargetId { get; set; }
  public string Target { get; set; }
  public string Stop { get; set; }
  public string Reason { get; set; }
  public string Text { get; set; }
  public string Display
  {
   get
   {
    var where=String.Join(" · ",new[]{Target,Stop}.Where(v=>!String.IsNullOrEmpty(v)).ToArray());
    return Time+"  "+Reason+(where.Length>0?"\n"+where:"")+
        (String.IsNullOrEmpty(Challenge)?"":"\nChallenge: "+Challenge)+(String.IsNullOrEmpty(Text)?"":"\n"+Text);
   }
  }
 }

 public class Help
 {
  public string Label { get; set; }
  public string TargetId { get; set; }
  public string Item { get; set; }
 }

 public class PlacePoint
 {
  public double X { get; set; }
  public double Y { get; set; }
  public string Near { get; set; }

  // finder place name -> position on the map; interiors point at their outside door
  internal static Dictionary<string,PlacePoint> Load()
  {
   using(var stream=Program.Resource("Places"))
   using(var reader=new StreamReader(stream))
    return new JavaScriptSerializer{MaxJsonLength=Int32.MaxValue}.Deserialize<Dictionary<string,PlacePoint>>(reader.ReadToEnd());
  }
 }

 // The map mod in the game reads this small file and puts your waypoint there.
 internal static class GamePin
 {
  internal const string FileName="AppalachiaGuidePin.xml";
  internal static readonly TimeSpan Lifetime=TimeSpan.FromMinutes(10);

  // FO76_DIR if set, otherwise the game is looked up in Steam's library list
  internal static string DataFolder()
  {
   var roots=new List<string>();
   var chosen=Environment.GetEnvironmentVariable("FO76_DIR");
   if(!String.IsNullOrEmpty(chosen)) roots.Add(chosen);
   var steam=Microsoft.Win32.Registry.GetValue(@"HKEY_CURRENT_USER\Software\Valve\Steam","SteamPath",null) as string;
   if(steam!=null)
   {
    var libraries=new List<string>{steam};
    var list=System.IO.Path.Combine(steam,@"steamapps\libraryfolders.vdf");
    if(File.Exists(list))
     foreach(System.Text.RegularExpressions.Match found in Regex.Matches(File.ReadAllText(list),"\"path\"\\s+\"([^\"]+)\""))
      libraries.Add(found.Groups[1].Value.Replace(@"\\",@"\"));
    roots.AddRange(libraries.Select(l=>System.IO.Path.Combine(l,@"steamapps\common\Fallout76")));
   }
   return roots.Select(r=>System.IO.Path.Combine(r,"Data"))
       .FirstOrDefault(d=>File.Exists(System.IO.Path.Combine(d,"SeventySix.esm")));
  }

  internal static string Xml(string name,double x,double y)
  {
   var stamp=(long)(DateTime.UtcNow-new DateTime(1970,1,1,0,0,0,DateTimeKind.Utc)).TotalMilliseconds;
   return "<pin x=\""+Math.Round(x).ToString(CultureInfo.InvariantCulture)+"\" y=\""+Math.Round(y).ToString(CultureInfo.InvariantCulture)+
       "\" t=\""+stamp.ToString(CultureInfo.InvariantCulture)+"\" name=\""+System.Security.SecurityElement.Escape(name)+"\"/>";
  }
 }

 internal static class Theme
 {
  internal static Brush Paint(string colour)
  {
   var brush=new SolidColorBrush((Color)ColorConverter.ConvertFromString(colour));
   brush.Freeze();
   return brush;
  }
  internal static readonly Brush Ink=Paint("#F6EFDC"),Gold=Paint("#FFD98B"),Muted=Paint("#BECBBF"),
      Back=Paint("#101813"),Panel=Paint("#1B2A21"),Dark=Paint("#0A120D"),Blue=Paint("#9BD8FF"),Green=Paint("#A2E3BD");

  internal static Window Dialog(string title,double width,double height,Window owner,UIElement content)
  {
   var window=new Window{Title=title,Width=width,Height=height,Background=Back,Foreground=Ink,
       FontFamily=new FontFamily("Segoe UI"),FontSize=15,Content=content,
       WindowStartupLocation=WindowStartupLocation.CenterScreen};
   if(owner!=null && owner.IsVisible)
   {
    window.Owner=owner;
    window.Topmost=owner.Topmost;
    window.WindowStartupLocation=WindowStartupLocation.CenterOwner;
   }
   window.PreviewKeyDown+=(sender,args)=>{ if(args.Key==Key.Escape) { window.Close(); args.Handled=true; } };
   return window;
  }

  internal static Button Button(string text,Action click)
  {
   var button=new Button{Content=text,Padding=new Thickness(10,4,10,4),Margin=new Thickness(0,0,6,6)};
   button.Click+=(sender,args)=>click();
   return button;
  }

  internal static ListBox Wrapped(string property)
  {
   var list=new ListBox{Background=Panel,Foreground=Ink};
   ScrollViewer.SetHorizontalScrollBarVisibility(list,ScrollBarVisibility.Disabled);
   var text=new FrameworkElementFactory(typeof(TextBlock));
   text.SetBinding(TextBlock.TextProperty,property==null?new System.Windows.Data.Binding():new System.Windows.Data.Binding(property));
   text.SetValue(TextBlock.TextWrappingProperty,TextWrapping.Wrap);
   text.SetValue(TextBlock.MarginProperty,new Thickness(2,4,2,4));
   list.ItemTemplate=new DataTemplate{VisualTree=text};
   return list;
  }
 }

 // Small JSON files next to the game profile; a damaged file is kept aside, never overwritten silently.
 internal static class Store
 {
  internal static T Load<T>(string path) where T:class,new()
  {
   try
   {
    if(!File.Exists(path)) return new T();
    return new JavaScriptSerializer().Deserialize<T>(File.ReadAllText(path)) ?? new T();
   }
   catch(ArgumentException) {}
   catch(InvalidOperationException) {}
   catch(IOException) { return new T(); }
   try { File.Copy(path,path+".damaged-"+DateTime.Now.ToString("yyyyMMdd-HHmmss"),true); }
   catch(IOException) {}
   return new T();
  }

  internal static bool Save(string path,object value)
  {
   try
   {
    string temp=path+".pending";
    File.WriteAllText(temp,new JavaScriptSerializer().Serialize(value));
    if(File.Exists(path)) File.Replace(temp,path,null);
    else File.Move(temp,path);
    return true;
   }
   catch(IOException) { return false; }
   catch(UnauthorizedAccessException) { return false; }
  }
 }

 internal static class Match
 {
  private static readonly string[] Insects={"bloodbugs","radroaches","ticks","bloatflies","stingwings","ants","cavecrickets"};

  private static bool Mentions(string text,string phrase)
  {
   return Regex.IsMatch(text,@"(?<![a-z])"+Regex.Escape(phrase)+@"(s|es)?(?![a-z])",RegexOptions.IgnoreCase);
  }

  private static string Singular(string name)
  {
   var lower=name.ToLowerInvariant();
   if(lower.EndsWith("flies")) return lower.Substring(0,lower.Length-3)+"y";
   if(lower.EndsWith("roaches")) return lower.Substring(0,lower.Length-2);
   return lower.EndsWith("s")?lower.Substring(0,lower.Length-1):lower;
  }

  internal static List<Help> For(string challenge,IEnumerable<Target> targets,IEnumerable<string> items)
  {
   var help=new List<Help>();
   if(String.IsNullOrWhiteSpace(challenge)) return help;
   var enemies=targets.Where(t=>t.Kind=="Enemy").ToList();
   var found=enemies.Where(t=>Mentions(challenge,Singular(t.Name))||Mentions(challenge,t.Name)).ToList();
   if(Mentions(challenge,"insect")||Mentions(challenge,"bug"))
    found=Insects.Select(id=>enemies.FirstOrDefault(t=>t.Id==id)).Where(t=>t!=null).Union(found).ToList();
   foreach(var target in targets.Where(t=>t.Kind!="Enemy" && Mentions(challenge,t.Name))) found.Add(target);
   help.AddRange(found.Take(7).Select(t=>new Help{Label="Route: "+t.Name,TargetId=t.Id}));
   var named=items.Where(i=>i.Length>=4 && Mentions(challenge,i)).Distinct().OrderByDescending(i=>i.Length).ToList();
   named=named.Where(i=>!named.Any(longer=>longer!=i && longer.IndexOf(i,StringComparison.OrdinalIgnoreCase)>=0)).ToList();
   help.AddRange(named.Take(4).Select(i=>new Help{Label="Waar vind ik: "+i,Item=i}));
   return help;
  }
 }

 internal sealed class Minimap
 {
  private const double Side=340;
  private static readonly double[] Spans={170,300,520,900,1600,4096};
  private readonly BitmapSource map;
  private readonly Canvas canvas=new Canvas{Width=Side,Height=Side,ClipToBounds=true,Cursor=Cursors.Cross};
  private readonly TextBlock status=new TextBlock{TextWrapping=TextWrapping.Wrap,FontSize=12,Margin=new Thickness(0,5,0,0)};
  private readonly double metersPerUnit;
  private int zoom=2;
  private double left,top,span;
  private Landmark here,active;
  private List<Stop> others=new List<Stop>();
  public Window Window { get; private set; }
  public Action<double,double> Placed;
  public Action Next;
  public Action Waypoint;
  private readonly List<Landmark> places;

  internal Minimap(BitmapSource map,double metersPerUnit,List<Landmark> places)
  {
   this.places=places;
   this.map=map;
   this.metersPerUnit=metersPerUnit;
   var root=new StackPanel{Margin=new Thickness(8)};
   var bar=new WrapPanel();
   bar.Children.Add(Theme.Button("  +  ",()=>Zoom(-1)));
   bar.Children.Add(Theme.Button("  −  ",()=>Zoom(1)));
   bar.Children.Add(Theme.Button("Gezien · volgende",()=>{ if(Next!=null) Next(); }));
   bar.Children.Add(Theme.Button("Waypoint in spel",()=>{ if(Waypoint!=null) Waypoint(); }));
   root.Children.Add(bar);
   root.Children.Add(canvas);
   root.Children.Add(status);
   Window=new Window{Title="Minimap",SizeToContent=SizeToContent.WidthAndHeight,Content=root,
       Background=Theme.Back,Foreground=Theme.Ink,FontFamily=new FontFamily("Segoe UI"),Topmost=true,
       WindowStyle=WindowStyle.ToolWindow,ResizeMode=ResizeMode.NoResize,ShowActivated=false,
       WindowStartupLocation=WindowStartupLocation.Manual,Left=SystemParameters.WorkArea.Right-370,Top=SystemParameters.WorkArea.Top+10};
   canvas.MouseLeftButtonUp+=(sender,args)=>{
    var at=args.GetPosition(canvas);
    if(Placed!=null) Placed(left+at.X/Side*span,top+at.Y/Side*span);
   };
   canvas.MouseWheel+=(sender,args)=>Zoom(args.Delta>0?-1:1);
  }

  private void Zoom(int step)
  {
   zoom=Math.Max(0,Math.Min(Spans.Length-1,zoom+step));
   Draw();
  }

  internal void Update(Landmark you,Landmark selected,IEnumerable<Stop> stops)
  {
   here=you;
   active=selected;
   others=stops.ToList();
   Draw();
  }

  private void Draw()
  {
   canvas.Children.Clear();
   var centre=here ?? active;
   span=Spans[zoom];
   double x=centre==null?2048:centre.X,y=centre==null?2048:centre.Y;
   left=Math.Max(0,Math.Min(4096-span,x-span/2));
   top=Math.Max(0,Math.Min(4096-span,y-span/2));
   double scale=map.PixelWidth/4096.0;
   var crop=new Int32Rect((int)(left*scale),(int)(top*scale),(int)(span*scale),(int)(span*scale));
   canvas.Children.Add(new Image{Source=new CroppedBitmap(map,crop),Width=Side,Height=Side,Stretch=Stretch.Fill});
   foreach(var stop in others.Where(s=>s!=active)) Dot(stop,Theme.Green,9,false);
   if(here!=null && active!=null)
    canvas.Children.Add(new Line{X1=Screen(here.X,left),Y1=Screen(here.Y,top),
        X2=Math.Max(6,Math.Min(Side-6,Screen(active.X,left))),Y2=Math.Max(6,Math.Min(Side-6,Screen(active.Y,top))),
        Stroke=Theme.Gold,StrokeThickness=2,StrokeDashArray=new DoubleCollection{2,2},IsHitTestVisible=false});
   if(span<=900) Names(x,y);
   if(active!=null) Dot(active,Theme.Gold,17,true);
   if(here!=null) Dot(here,Theme.Blue,14,false);
   status.Text=Describe();
  }

  // closest places first; a name that would cover an earlier one is left out
  private void Names(double x,double y)
  {
   var taken=new List<Rect>();
   var near=places.Where(p=>p.X>left && p.X<left+span && p.Y>top && p.Y<top+span)
       .OrderBy(p=>active!=null && Math.Abs(p.X-active.X)<3 && Math.Abs(p.Y-active.Y)<3?-1:(p.X-x)*(p.X-x)+(p.Y-y)*(p.Y-y));
   foreach(var place in near)
   {
    var name=new Border{Background=Theme.Paint("#C00A120D"),CornerRadius=new CornerRadius(3),Padding=new Thickness(3,0,3,1),
        IsHitTestVisible=false,Child=new TextBlock{Text=place.Name,FontSize=10,Foreground=Theme.Ink}};
    name.Measure(new Size(Side,Side));
    var size=name.DesiredSize;
    var at=new Rect(Math.Max(0,Math.Min(Side-size.Width,Screen(place.X,left)-size.Width/2)),
        Math.Max(0,Math.Min(Side-size.Height,Screen(place.Y,top)+5)),size.Width,size.Height);
    if(taken.Any(other=>other.IntersectsWith(at))) continue;
    taken.Add(at);
    Dot(place,Theme.Ink,6,false);
    Canvas.SetLeft(name,at.X);
    Canvas.SetTop(name,at.Y);
    canvas.Children.Add(name);
    if(taken.Count==14) break;
   }
  }

  private double Screen(double value,double start) { return (value-start)/span*Side; }

  private void Dot(Landmark at,Brush colour,double size,bool keepInside)
  {
   double x=Screen(at.X,left),y=Screen(at.Y,top);
   if(keepInside) { x=Math.Max(6,Math.Min(Side-6,x)); y=Math.Max(6,Math.Min(Side-6,y)); }
   if(x<0||y<0||x>Side||y>Side) return;
   var dot=new Ellipse{Width=size,Height=size,Fill=colour,Stroke=Theme.Dark,StrokeThickness=2,IsHitTestVisible=false};
   Canvas.SetLeft(dot,x-size/2);
   Canvas.SetTop(dot,y-size/2);
   canvas.Children.Add(dot);
  }

  private string Describe()
  {
   if(active==null && here==null) return "Kies een route in de Guide, of klik op de kaart waar je staat.";
   var goal=active as Stop;
   string name=goal!=null?goal.Name:active!=null?active.Name:"";
   if(here==null || active==null)
    return (name.Length>0?"Doel: "+name+"\n":"")+"Klik op de kaart waar jij staat (blauw). De kaart volgt je niet vanzelf.";
   double dx=active.X-here.X,dy=here.Y-active.Y,far=Math.Sqrt(dx*dx+dy*dy)*metersPerUnit;
   string[] winds={"oost","noordoost","noord","noordwest","west","zuidwest","zuid","zuidoost"};
   var way=winds[((int)Math.Round(Math.Atan2(dy,dx)/(Math.PI/4))+8)%8];
   return "Doel: "+name+"\n"+(far<40?"Je bent er.":"±"+(Math.Round(far/10)*10)+" m naar het "+way+" (vanaf het blauwe punt).");
  }

  internal int Drawn { get { return canvas.Children.Count; } }
  internal UIElement Root { get { return (UIElement)Window.Content; } }
 }

 internal sealed partial class GuideWindow
 {
  private const string MyPlace="Mijn plek";
  private ChallengeData challenges;
  private List<Note> notes;
  private Followed followed;
  private bool filling;
  private string challengePath,notesPath;
  private List<string> itemNames;
  private Minimap minimap;
  private BitmapSource minimapImage;
  private Landmark me;
  private Action<Window> present=window=>window.ShowDialog();
  private Dictionary<string,PlacePoint> places;
  private string pinPath;
  private DispatcherTimer pinExpiry;

  private void LoadCompanion(string testPath)
  {
   var profile=System.IO.Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments),"My Games","Fallout 76");
   challengePath=testPath==null?System.IO.Path.Combine(profile,"Appalachia Challenge.json"):testPath+".challenge.json";
   notesPath=testPath==null?System.IO.Path.Combine(profile,"Appalachia Notes.json"):testPath+".notes.json";
   using(var stream=Program.Resource("Challenges"))
   using(var reader=new StreamReader(stream))
    challenges=new JavaScriptSerializer{MaxJsonLength=Int32.MaxValue}.Deserialize<ChallengeData>(reader.ReadToEnd());
   followed=Store.Load<Followed>(challengePath);
   if(followed.Items==null) followed.Items=new List<Challenge>();
   notes=Store.Load<List<Note>>(notesPath);
   AddSpawnPoints();
   places=PlacePoint.Load();
   var gameData=testPath==null?GamePin.DataFolder():null;
   pinPath=testPath!=null?testPath+".pin.xml":gameData==null?null:System.IO.Path.Combine(gameData,GamePin.FileName);
   if(pinPath!=null && File.Exists(pinPath) && DateTime.UtcNow-File.GetLastWriteTimeUtc(pinPath)>GamePin.Lifetime) DeletePin();
  }

  private void DeletePin()
  {
   if(pinExpiry!=null) pinExpiry.Stop();
   try { if(pinPath!=null) File.Delete(pinPath); }
   catch(IOException) {}
   catch(UnauthorizedAccessException) {}
  }

  internal bool SetGameWaypoint(string name,double x,double y)
  {
   bool written=false;
   if(pinPath!=null)
    try { File.WriteAllText(pinPath,GamePin.Xml(name,x,y)); written=true; }
    catch(IOException) {}
    catch(UnauthorizedAccessException) {}
   if(written)
   {
    if(pinExpiry==null)
    {
     pinExpiry=new DispatcherTimer{Interval=GamePin.Lifetime};
     pinExpiry.Tick+=(sender,args)=>DeletePin();
    }
    pinExpiry.Stop();
    pinExpiry.Start();
   }
   mapStatus.Text=written?"Waypoint voor "+name+" klaargezet. Open binnen 10 minuten je kaart in het spel (M)."
       :"Kon de waypoint niet in de spelmap zetten.";
   return written;
  }

  private void WaypointToStop()
  {
   var stop=stops.SelectedItem as Stop;
   if(IsJarRoute) mapStatus.Text="Voor de jars op de Skyline-kaart werkt de waypoint niet.";
   else if(stop!=null) SetGameWaypoint(stop.Name,stop.X,stop.Y);
   else mapStatus.Text="Kies eerst een stop in de route.";
  }

  // show a finder result on the guide's map and hand it to the game
  internal void ShowPlace(string name,double x,double y,string detail)
  {
   if(compact) ToggleCompact();
   data.Targets.RemoveAll(t=>t.Id=="found");
   var target=new Target{Id="found",Name="Gevonden plek",Kind="Plek",Source="",Atlas="Uit 'Waar vind ik?'",
       Guide="Goud op de kaart is de plek.",Stops=new List<Stop>{new Stop{Name=name,Label=name,Detail=detail,X=x,Y=y}}};
   data.Targets.Add(target);
   query.Text="";
   RefreshTargets();
   targets.SelectedItem=target;
   targets.ScrollIntoView(target);
   SetGameWaypoint(name,x,y);
   if(Window.IsVisible)
   {
    if(Window.WindowState==WindowState.Minimized) Window.WindowState=WindowState.Normal;
    Window.Activate();
   }
  }

  // fixed spawn points from the game files go first in the matching enemy route
  private void AddSpawnPoints()
  {
   foreach(var set in challenges.Spawns)
   {
    var target=data.Targets.FirstOrDefault(t=>t.Id==set.Id);
    if(target==null)
    {
     target=new Target{Id=set.Id,Name=set.Name,Kind="Enemy",Source="",Atlas="Vaste spawnpunten uit je spelbestanden",
         Guide="Ga de punten af tot je ze vindt. Spawns verschillen per server.",Stops=new List<Stop>()};
     data.Targets.Add(target);
    }
    var known=new HashSet<string>(set.Stops.Select(s=>s.Name),StringComparer.OrdinalIgnoreCase);
    target.Stops=set.Stops.Concat(target.Stops.Where(s=>!known.Contains(s.Name))).ToList();
   }
  }

  private void BindCompanion()
  {
   Get<Button>("AddDaily").Click+=(sender,args)=>PickChallenge("Daily");
   Get<Button>("AddWeekly").Click+=(sender,args)=>PickChallenge("Weekly");
   Get<Button>("ChallengeDone").Click+=(sender,args)=>ToggleDone();
   Get<Button>("ChallengeRemove").Click+=(sender,args)=>RemoveChallenge();
   Get<Button>("ClearDaily").Click+=(sender,args)=>ClearKind("Daily");
   Get<Button>("ClearWeekly").Click+=(sender,args)=>ClearKind("Weekly");
   Get<ListBox>("ChallengeList").SelectionChanged+=(sender,args)=>{
    if(filling) return;
    SelectChallenge(Get<ListBox>("ChallengeList").SelectedIndex);
   };
   Get<Button>("ReportUnclear").Click+=(sender,args)=>ReportUnclear();
   Get<Button>("ShowNotes").Click+=(sender,args)=>ShowNotes();
   Get<Button>("ShowMinimap").Click+=(sender,args)=>ToggleMinimap();
   Get<Button>("GameWaypoint").Click+=(sender,args)=>WaypointToStop();
   dots.MouseRightButtonUp+=(sender,args)=>{
    if(IsJarRoute) return;
    var at=args.GetPosition(dots);
    SetMyPlace(at.X/CanvasSize*CoordinateSize,at.Y/CanvasSize*CoordinateSize);
   };
   Window.Closed+=(sender,args)=>{ if(minimap!=null) minimap.Window.Close(); };
   RefreshChallenge();
   RefreshNoteCount();
  }

  private Challenge Current
  {
   get { return followed.Selected>=0 && followed.Selected<followed.Items.Count?followed.Items[followed.Selected]:null; }
  }

  private string CurrentName { get { return Current==null?"":Current.Name; } }

  private void RefreshChallenge()
  {
   var list=Get<ListBox>("ChallengeList");
   filling=true;
   list.Items.Clear();
   foreach(var item in followed.Items) list.Items.Add(item.ToString());
   list.SelectedIndex=Current==null?-1:followed.Selected;
   filling=false;
   list.Visibility=followed.Items.Count>0?Visibility.Visible:Visibility.Collapsed;
   var done=followed.Items.Count(i=>i.Done);
   Get<TextBlock>("ChallengeName").Text=followed.Items.Count==0
       ?"Voeg de dailies en weeklies uit je spel toe."
       :done+" van "+followed.Items.Count+" klaar. Klik er een aan voor de route.";
   var name=CurrentName;
   var help=Match.For(name,data.Targets,ItemNames());
   var panel=Get<WrapPanel>("ChallengeHelp");
   panel.Children.Clear();
   foreach(var entry in help)
   {
    var choice=entry;
    var button=new Button{Content=choice.Label,FontSize=12,Padding=new Thickness(7,2,7,2)};
    button.Click+=(sender,args)=>Follow(choice);
    panel.Children.Add(button);
   }
   if(name.Length>0 && help.Count==0)
    panel.Children.Add(new TextBlock{Text="Hier heb ik geen route voor. Klik 'Onduidelijk' en noteer wat je niet snapt.",
        Foreground=Theme.Muted,FontSize=12,TextWrapping=TextWrapping.Wrap,MaxWidth=330,Margin=new Thickness(0,0,0,6)});
  }

  private void SaveChallenges()
  {
   if(!Store.Save(challengePath,followed)) mapStatus.Text="Kon je challenges niet opslaan.";
   RefreshChallenge();
  }

  // selecting a challenge jumps to its first route; the finder only opens from its button
  private void SelectChallenge(int index)
  {
   followed.Selected=index;
   SaveChallenges();
   var first=Match.For(CurrentName,data.Targets,ItemNames()).FirstOrDefault(h=>h.TargetId!=null);
   if(first!=null) Follow(first);
  }

  internal void AddChallenge(Challenge pick)
  {
   var index=followed.Items.FindIndex(i=>i.Kind==pick.Kind && String.Equals(i.Name,pick.Name,StringComparison.OrdinalIgnoreCase));
   if(index<0)
   {
    followed.Items.Add(new Challenge{Name=pick.Name,Kind=pick.Kind,Count=pick.Count});
    index=followed.Items.Count-1;
   }
   SelectChallenge(index);
  }

  private void ToggleDone()
  {
   if(Current==null) return;
   Current.Done=!Current.Done;
   // move on to the next one that still needs doing
   var next=Current.Done?followed.Items.FindIndex(i=>!i.Done):-1;
   if(next>=0) SelectChallenge(next);
   else SaveChallenges();
  }

  private void RemoveChallenge()
  {
   if(Current==null) return;
   followed.Items.RemoveAt(followed.Selected);
   followed.Selected=Math.Min(followed.Selected,followed.Items.Count-1);
   SaveChallenges();
  }

  private void ClearKind(string kind)
  {
   var keep=Current;
   followed.Items.RemoveAll(i=>i.Kind==kind);
   followed.Selected=followed.Items.IndexOf(keep);
   SaveChallenges();
  }

  private IEnumerable<string> ItemNames()
  {
   if(itemNames==null) itemNames=ShopWindow.ItemNames();
   return itemNames;
  }

  private void Follow(Help help)
  {
   if(help.Item!=null)
   {
    OpenShops();
    shops.Ask(help.Item);
    return;
   }
   var target=data.Targets.FirstOrDefault(t=>t.Id==help.TargetId);
   if(target==null) return;
   query.Text="";
   targets.SelectedItem=target;
   targets.ScrollIntoView(target);
  }

  // stays open, so you can copy your whole in-game list in one go
  private void PickChallenge(string kind)
  {
   var root=new DockPanel{Margin=new Thickness(12)};
   var top=new StackPanel();
   var modes=new WrapPanel();
   var hint=new TextBlock{Text="Typ een stuk van de Engelse tekst uit je spel en dubbelklik om toe te voegen. Staat hij er niet bij, "+
       "dan voeg je je eigen tekst toe.",TextWrapping=TextWrapping.Wrap,FontSize=12,Foreground=Theme.Muted};
   var box=new TextBox{Padding=new Thickness(8,6,8,6),Margin=new Thickness(0,6,0,6)};
   var list=Theme.Wrapped("Title");
   var added=new TextBlock{TextWrapping=TextWrapping.Wrap,Foreground=Theme.Green,Margin=new Thickness(0,6,0,0)};
   var buttons=new WrapPanel{Margin=new Thickness(0,8,0,0)};
   top.Children.Add(modes);
   top.Children.Add(hint);
   top.Children.Add(box);
   DockPanel.SetDock(top,Dock.Top);
   DockPanel.SetDock(buttons,Dock.Bottom);
   DockPanel.SetDock(added,Dock.Bottom);
   root.Children.Add(top);
   root.Children.Add(buttons);
   root.Children.Add(added);
   root.Children.Add(list);
   var window=Theme.Dialog("Challenge toevoegen",560,640,Window,root);
   Action search=()=>{
    list.ItemsSource=SearchChallenges(box.Text,kind);
   };
   foreach(var mode in new[]{"Daily","Weekly","Overig"})
   {
    var choice=mode;
    var radio=new RadioButton{Content=mode=="Overig"?"Overig (lifetime, events)":mode,IsChecked=mode==kind,Foreground=Theme.Ink,
        Margin=new Thickness(0,0,14,6)};
    radio.Checked+=(sender,args)=>{ kind=choice; search(); };
    modes.Children.Add(radio);
   }
   Action add=()=>{
    var picked=list.SelectedItem as Challenge;
    if(picked==null && box.Text.Trim().Length>0) picked=new Challenge{Name=box.Text.Trim(),Kind=kind};
    if(picked==null) return;
    AddChallenge(picked);
    added.Text="✓ Toegevoegd: "+picked.Name;
    box.SelectAll();
    box.Focus();
   };
   buttons.Children.Add(Theme.Button("Toevoegen",add));
   buttons.Children.Add(Theme.Button("Mijn eigen tekst toevoegen",()=>{ list.SelectedItem=null; add(); }));
   buttons.Children.Add(Theme.Button("Sluiten",window.Close));
   box.TextChanged+=(sender,args)=>search();
   box.KeyDown+=(sender,args)=>{
    if(args.Key!=Key.Enter) return;
    if(list.Items.Count>0 && list.SelectedItem==null) list.SelectedIndex=0;
    add();
   };
   list.MouseDoubleClick+=(sender,args)=>add();
   search();
   window.ContentRendered+=(sender,args)=>box.Focus();
   present(window);
  }

  private List<Challenge> SearchChallenges(string text,string kind)
  {
   var terms=text.Split(new[]{' '},StringSplitOptions.RemoveEmptyEntries);
   return challenges.Challenges.Where(c=>c.Kind==kind && terms.All(t=>c.Name.IndexOf(t,StringComparison.OrdinalIgnoreCase)>=0))
       .Take(300).ToList();
  }

  internal bool AddNote(string reason,string text)
  {
   var stop=stops.SelectedItem as Stop;
   notes.Add(new Note{Time=DateTime.Now.ToString("yyyy-MM-dd HH:mm"),Challenge=CurrentName,
       TargetId=selected==null?"":selected.Id,Target=selected==null?"":selected.Name,Stop=stop==null?"":stop.Name,
       Reason=reason,Text=(text??"").Trim()});
   var saved=Store.Save(notesPath,notes);
   RefreshNoteCount();
   UpdateStop();
   if(!saved) mapStatus.Text="Kon de notitie niet opslaan.";
   return saved;
  }

  private void RefreshNoteCount()
  {
   Get<Button>("ShowNotes").Content="Notities ("+notes.Count+")";
  }

  // shown under the selected stop, so you see what you noted last time
  private string NotesFor(Stop stop)
  {
   if(stop==null||selected==null||notes==null) return "";
   return String.Join("",notes.Where(n=>n.TargetId==selected.Id && n.Stop==stop.Name)
       .Select(n=>"\n⚠ Jouw notitie: "+n.Reason+(n.Text.Length>0?" · "+n.Text:"")).ToArray());
  }

  private void ReportUnclear()
  {
   var stop=stops.SelectedItem as Stop;
   var root=new StackPanel{Margin=new Thickness(12)};
   var about=new[]{CurrentName,selected==null?null:selected.Name,stop==null?null:stop.Name}.Where(v=>!String.IsNullOrEmpty(v));
   root.Children.Add(new TextBlock{Text=String.Join(" · ",about.ToArray()),TextWrapping=TextWrapping.Wrap,Foreground=Theme.Gold});
   var reason=new ComboBox{Margin=new Thickness(0,8,0,8),Foreground=Theme.Dark,
       ItemsSource=new[]{"Ik weet niet waar het is","Vijand is er niet","Item is er niet","Route of uitleg klopt niet","Anders"}};
   reason.SelectedIndex=0;
   var box=new TextBox{Height=110,AcceptsReturn=true,TextWrapping=TextWrapping.Wrap,Padding=new Thickness(6)};
   var buttons=new WrapPanel{Margin=new Thickness(0,10,0,0)};
   root.Children.Add(reason);
   root.Children.Add(box);
   root.Children.Add(buttons);
   var window=Theme.Dialog("Onduidelijk melden",480,300,Window,root);
   buttons.Children.Add(Theme.Button("Opslaan",()=>{ AddNote((string)reason.SelectedItem,box.Text); window.Close(); }));
   buttons.Children.Add(Theme.Button("Annuleren",window.Close));
   window.ContentRendered+=(sender,args)=>box.Focus();
   present(window);
  }

  private void ShowNotes()
  {
   var root=new DockPanel{Margin=new Thickness(12)};
   var list=Theme.Wrapped("Display");
   var buttons=new WrapPanel{Margin=new Thickness(0,8,0,0)};
   var where=new TextBlock{Text="Opgeslagen in: "+notesPath,FontSize=11,Foreground=Theme.Muted,TextWrapping=TextWrapping.Wrap};
   DockPanel.SetDock(where,Dock.Bottom);
   DockPanel.SetDock(buttons,Dock.Bottom);
   root.Children.Add(where);
   root.Children.Add(buttons);
   root.Children.Add(list);
   Action fill=()=>list.ItemsSource=Enumerable.Reverse(notes).ToList();
   var window=Theme.Dialog("Mijn notities",560,560,Window,root);
   buttons.Children.Add(Theme.Button("Opgelost · verwijderen",()=>{
    var note=list.SelectedItem as Note;
    if(note==null) return;
    notes.Remove(note);
    Store.Save(notesPath,notes);
    fill();
    RefreshNoteCount();
    UpdateStop();
   }));
   buttons.Children.Add(Theme.Button("Kopieer alles",()=>{
    try { Clipboard.SetText(String.Join("\r\n\r\n",notes.Select(n=>n.Display.Replace("\n","\r\n")).ToArray())); }
    catch(ExternalException) {}
   }));
   fill();
   present(window);
  }

  private void SetMyPlace(double x,double y)
  {
   if(me==null) me=new Landmark{Name=MyPlace};
   me.X=Math.Max(0,Math.Min(CoordinateSize,x));
   me.Y=Math.Max(0,Math.Min(CoordinateSize,y));
   SetOrigin(me);
   RefreshStops();
  }

  private Minimap Map()
  {
   if(minimap!=null) return minimap;
   if(minimapImage==null) minimapImage=LoadImage("MiniMap");
   minimap=new Minimap(minimapImage,challenges.MetersPerUnit,data.Landmarks);
   minimap.Placed=SetMyPlace;
   minimap.Next=MarkCurrentChecked;
   minimap.Waypoint=WaypointToStop;
   minimap.Window.Closed+=(sender,args)=>minimap=null;
   return minimap;
  }

  internal void ToggleMinimap()
  {
   if(minimap!=null && minimap.Window.IsVisible) { minimap.Window.Close(); return; }
   Map().Window.Show();
   RefreshMinimap();
  }

  private void RefreshMinimap()
  {
   if(minimap==null) return;
   if(IsJarRoute) minimap.Update(null,null,new Stop[0]);
   else minimap.Update(SelectedOrigin(),stops.SelectedItem as Stop,stops.Items.Cast<Stop>());
  }

  [DllImport("user32.dll")] private static extern bool RegisterHotKey(IntPtr window,int id,uint modifiers,uint key);
  [DllImport("user32.dll")] private static extern bool UnregisterHotKey(IntPtr window,int id);

  // Ctrl+Alt+N shows or hides the minimap while the game has focus (Ctrl+Alt+M was taken by another program)
  internal void RegisterMinimapKey()
  {
   const int id=0x4D4D,hotKeyMessage=0x0312;
   var handle=new WindowInteropHelper(Window).EnsureHandle();
   HwndSource.FromHwnd(handle).AddHook((IntPtr hwnd,int message,IntPtr wParam,IntPtr lParam,ref bool handled)=>{
    if(message==hotKeyMessage && wParam.ToInt32()==id) { ToggleMinimap(); handled=true; }
    return IntPtr.Zero;
   });
   // the button only names the key when Windows really gave it to us
   if(RegisterHotKey(handle,id,0x0001|0x0002,0x4E)) Get<Button>("ShowMinimap").Content="Minimap  (Ctrl+Alt+N)";
   Window.Closed+=(sender,args)=>UnregisterHotKey(handle,id);
  }

  // the finder's own button must reach the same code
  private void OpenShopsForTest()
  {
   var finder=new ShopWindow();
   var shown="";
   finder.ShowOnMap=(name,x,y,detail)=>shown=name;
   finder.Ask("InstaMash");
   finder.Locate();
   if(shown!="Ingang Vault 79") throw new Exception("Finder map button: "+shown);
   finder.Window.Close();
  }

  private string VerifyCompanion()
  {
   var items=ItemNames().ToList();
   var mash=Match.For("Collect a box of InstaMash",data.Targets,items);
   if(!mash.Any(h=>h.Item=="InstaMash")) throw new Exception("InstaMash must lead to the finder");
   var bugs=Match.For("Kill Insects and Bugs",data.Targets,items);
   if(bugs.Count==0||bugs[0].TargetId!="bloodbugs") throw new Exception("Bugs must point at Bloodbugs first");
   if(!Match.For("Kill a Bloodbug",data.Targets,items).Any(h=>h.TargetId=="bloodbugs")) throw new Exception("Single bloodbug");
   var instamash=SearchChallenges("box InstaMash","Daily");
   if(instamash.Count!=2) throw new Exception("InstaMash dailies");
   var insects=SearchChallenges("Kill Insects","Daily").First(c=>c.Name=="Kill Insects");
   var weekly=SearchChallenges("Kill Insects","Weekly").First(c=>c.Name=="Kill Insects");
   if(insects.Count!=5||weekly.Count!=30) throw new Exception("Daily and weekly counts");
   AddChallenge(instamash[0]);
   AddChallenge(weekly);
   AddChallenge(insects);
   AddChallenge(insects);
   if(followed.Items.Count!=3) throw new Exception("No duplicates");
   if(selected==null||selected.Id!="bloodbugs"||!((Stop)stops.SelectedItem).Label.StartsWith("Vast spawnpunt")) throw new Exception("Following a challenge");
   ToggleDone();
   var saved=Store.Load<Followed>(challengePath);
   if(saved.Items.Count!=3||!saved.Items[2].Done||saved.Selected!=0) throw new Exception("Challenge persistence");
   ClearKind("Daily");
   if(followed.Items.Count!=1||followed.Items[0].Kind!="Weekly") throw new Exception("Clearing dailies");
   SelectChallenge(0);
   RemoveChallenge();
   if(followed.Items.Count!=0||Current!=null) throw new Exception("Removing");
   AddChallenge(insects);
   if(!AddNote("Vijand is er niet","test")||Store.Load<List<Note>>(notesPath).Count!=1) throw new Exception("Note persistence");
   if(stopDetail.Text.IndexOf("Jouw notitie",StringComparison.Ordinal)<0) throw new Exception("Note shown at its stop");
   Map();
   SetMyPlace(2096,2422);
   RefreshMinimap();
   if(minimap.Drawn<3||SelectedOrigin().Name!=MyPlace) throw new Exception("Minimap");
   SetMyPlace(1000,1000);
   if(SelectedOrigin().X!=1000) throw new Exception("Moving my place");
   var vault=places["Binnen: Vault 79"];
   ShowPlace("Ingang Vault 79",vault.X,vault.Y,"");
   if(selected==null||selected.Id!="found"||((Stop)stops.SelectedItem).X!=vault.X) throw new Exception("Show on map");
   var pin=System.Xml.Linq.XElement.Parse(File.ReadAllText(pinPath));
   if((double)pin.Attribute("x")!=vault.X||(double)pin.Attribute("y")!=vault.Y||(string)pin.Attribute("name")!="Ingang Vault 79")
    throw new Exception("Waypoint file");
   DeletePin();
   if(File.Exists(pinPath)) throw new Exception("Waypoint cleanup");
   OpenShopsForTest();
   File.Delete(challengePath);
   File.Delete(notesPath);
   return "; challenge following, notes, minimap and show-on-map waypoint";
  }

  // picture of the main window and minimap, to check the layout without opening anything
  internal void Snapshot(string path,string challenge)
  {
   var wanted=challenge.Split('|');
   foreach(var name in wanted.Reverse())
    AddChallenge(challenges.Challenges.First(c=>c.Name==name && c.Kind!="Overig"));
   var goal=stops.SelectedItem as Stop;
   if(goal!=null) SetMyPlace(goal.X-110,goal.Y+90);
   Map();
   RefreshMinimap();
   Save((FrameworkElement)Window.Content,new Size(1100,900),Window.Resources,path+".main.png");
   Save((FrameworkElement)minimap.Window.Content,new Size(356,440),null,path+".minimap.png");
   AddNote("Vijand is er niet","Voorbeeld: hier liep niets rond.");
   string[] pictures={".picker.png",".report.png",".notes.png"};
   Action[] open={()=>PickChallenge("Daily"),ReportUnclear,ShowNotes};
   for(int i=0;i<open.Length;i++)
   {
    var file=path+pictures[i];
    present=window=>Save((FrameworkElement)window.Content,new Size(window.Width-16,window.Height-40),null,file);
    open[i]();
   }
   File.Delete(challengePath);
   File.Delete(notesPath);
  }

  private static void Save(FrameworkElement content,Size size,ResourceDictionary resources,string path)
  {
   var window=(Window)content.Parent;
   window.Content=null;
   var margin=content.Margin;
   var surface=new Border{Background=Theme.Back,Width=size.Width,Height=size.Height};
   System.Windows.Documents.TextElement.SetForeground(surface,Theme.Ink);
   if(resources!=null) surface.Resources=resources;
   surface.Child=content;
   surface.Measure(size);
   surface.Arrange(new Rect(size));
   surface.UpdateLayout();
   var bitmap=new RenderTargetBitmap((int)size.Width,(int)size.Height,96,96,PixelFormats.Pbgra32);
   bitmap.Render(surface);
   var encoder=new PngBitmapEncoder();
   encoder.Frames.Add(BitmapFrame.Create(bitmap));
   using(var stream=File.Create(path)) encoder.Save(stream);
   surface.Child=null;
   window.Content=content;
   content.Margin=margin;
  }
 }
}
