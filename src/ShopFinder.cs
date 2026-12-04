using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Web.Script.Serialization;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Media;
using System.Windows.Media.Imaging;

namespace AppalachiaGuide
{
 public class ShopPage
 {
  public string Title { get; set; }
  public string Image { get; set; }
  public List<string> Text { get; set; }
 }

 public class Shop
 {
  public string Name { get; set; }
  public string Place { get; set; }
  public int Meters { get; set; }
  public bool Whitespring { get; set; }
  public List<string> Items { get; set; }
  public Dictionary<string,int> Odds { get; set; }
  public List<ShopPage> Pages { get; set; }
 }

 public class PickupPlace
 {
  public string Name { get; set; }
  public string Image { get; set; }
  public double MinX { get; set; }
  public double MinY { get; set; }
  public double Span { get; set; }
  public List<double> Start { get; set; }
  public string StartLabel { get; set; }
 }

 public class PickupSet
 {
  public int Place { get; set; }
  public List<List<double>> Points { get; set; }
 }

 public class PickupData
 {
  public List<PickupPlace> Places { get; set; }
  public Dictionary<string,List<PickupSet>> Items { get; set; }
 }

 public class Spot
 {
  public string Item { get; set; }
  public double X { get; set; }
  public double Y { get; set; }
  public double Z { get; set; }
 }

 public class ShopResult
 {
  public Shop Shop { get; set; }
  public List<string> Matches { get; set; }
  public int Chance { get; set; }

  internal static string Often(int percent)
  {
   return percent>=95?"altijd":percent>=60?"meestal":percent>=25?"soms":"zelden";
  }

  internal string Describe(string item)
  {
   int percent;
   if(Shop.Odds==null||!Shop.Odds.TryGetValue(item,out percent)) return item;
   return item+": "+Often(percent)+" (±"+percent+"%)";
  }

  public string Display
  {
   get
   {
    string where=Shop.Place+(Shop.Whitespring?" · ±"+Shop.Meters+" m lopen":"");
    string found=Matches.Count==0?"":"\n"+String.Join("\n",Matches.Take(3).Select(Describe).ToArray())+(Matches.Count>3?"\n+"+(Matches.Count-3)+" meer":"");
    return Shop.Name+"\n"+where+found;
   }
  }
 }

 public class PickupResult
 {
  public PickupPlace Place { get; set; }
  public List<Spot> Spots { get; set; }
  public int Parts { get; set; }
  public int Least { get; set; }
  public string Counts
  {
   get { return String.Join(", ",Spots.GroupBy(s=>s.Item).Select(g=>g.Count()+"× "+g.Key).ToArray()); }
  }
  public string Near { get; set; }
  public string Display { get { return Place.Name+(Near==null?"":"\ningang bij "+Near)+"\n"+Counts; } }
 }

 internal sealed class ShopWindow
 {
  private static readonly Brush Ink=Paint("#F6EFDC"),Gold=Paint("#FFD98B"),Muted=Paint("#BECBBF"),
      Back=Paint("#101813"),Panel=Paint("#1B2A21"),Dark=Paint("#0A120D"),Start=Paint("#9BD8FF");
  private static readonly Brush[] Colours={Paint("#FFD98B"),Paint("#FF7E60"),Paint("#C9A6FF"),Paint("#8CF0B0")};
  private readonly List<Shop> shops;
  private readonly PickupData pickups;
  private readonly byte[] shopArchive,pickupArchive;
  private readonly TextBox query=new TextBox();
  private readonly ListBox results=new ListBox();
  private readonly Image picture=new Image();
  private readonly TextBlock title=new TextBlock(),steps=new TextBlock(),stock=new TextBlock();
  private readonly Button previous=new Button(),next=new Button(),locate=new Button();
  private readonly Dictionary<string,PlacePoint> places=PlacePoint.Load();
  internal Action<string,double,double,string> ShowOnMap;
  private readonly RadioButton gather=new RadioButton(),buy=new RadioButton();
  private int page;
  public Window Window { get; private set; }

  private static Brush Paint(string colour)
  {
   var brush=new SolidColorBrush((Color)ColorConverter.ConvertFromString(colour));
   brush.Freeze();
   return brush;
  }

  private static byte[] Load(string resource)
  {
   using(var stream=Program.Resource(resource))
   using(var copy=new MemoryStream())
   {
    stream.CopyTo(copy);
    return copy.ToArray();
   }
  }

  private static T Json<T>(byte[] archive,string name)
  {
   using(var reader=new StreamReader(Entry(archive,name)))
    return new JavaScriptSerializer{MaxJsonLength=Int32.MaxValue}.Deserialize<T>(reader.ReadToEnd());
  }

  private static Stream Entry(byte[] archive,string name)
  {
   using(var zip=new ZipArchive(new MemoryStream(archive),ZipArchiveMode.Read))
   using(var source=zip.GetEntry(name).Open())
   {
    var copy=new MemoryStream();
    source.CopyTo(copy);
    copy.Position=0;
    return copy;
   }
  }

  private static BitmapImage Picture(byte[] archive,string name)
  {
   var image=new BitmapImage();
   image.BeginInit();
   image.CacheOption=BitmapCacheOption.OnLoad;
   image.StreamSource=Entry(archive,name);
   image.EndInit();
   image.Freeze();
   return image;
  }

  internal ShopWindow()
  {
   shopArchive=Load("ShopData");
   pickupArchive=Load("PickupData");
   shops=Json<List<Shop>>(shopArchive,"shops.json");
   pickups=Json<PickupData>(pickupArchive,"pickups.json");
   Build();
   query.Text="nuka cola";
  }

  private void Build()
  {
   Window=new Window{Title="Waar vind ik?",Width=1120,Height=Math.Min(800,SystemParameters.WorkArea.Height-20),
       MinWidth=760,MinHeight=500,Background=Back,Foreground=Ink,FontFamily=new FontFamily("Segoe UI"),FontSize=15,
       WindowStartupLocation=WindowStartupLocation.CenterScreen};
   var root=new Grid{Margin=new Thickness(14)};
   root.ColumnDefinitions.Add(new ColumnDefinition{Width=new GridLength(330)});
   root.ColumnDefinitions.Add(new ColumnDefinition());

   var left=new DockPanel{Margin=new Thickness(0,0,12,0)};
   var modes=new StackPanel{Orientation=Orientation.Horizontal,Margin=new Thickness(0,0,0,8)};
   buy.Content="Kopen";
   gather.Content="Oprapen / plukken";
   foreach(var mode in new[]{buy,gather})
   {
    mode.Foreground=Ink;
    mode.FontSize=17;
    mode.FontWeight=FontWeights.SemiBold;
    mode.Margin=new Thickness(0,0,18,0);
    mode.GroupName="mode";
    modes.Children.Add(mode);
   }
   buy.IsChecked=true;
   DockPanel.SetDock(modes,Dock.Top);
   var hint=new TextBlock{Text="Engelse naam uit het spel, meerdere mag: salt, pepper",FontSize=12,Foreground=Muted,TextWrapping=TextWrapping.Wrap};
   DockPanel.SetDock(hint,Dock.Top);
   query.Padding=new Thickness(8,6,8,6);
   query.Margin=new Thickness(0,4,0,8);
   query.FontSize=17;
   DockPanel.SetDock(query,Dock.Top);
   var quick=new WrapPanel();
   foreach(var word in new[]{"salt, pepper","nuka cola","sugar","spices","corn","stimpak","purified water"})
   {
    var term=word;
    var button=new Button{Content=term,Margin=new Thickness(0,0,5,5),Padding=new Thickness(7,2,7,2)};
    button.Click+=(sender,args)=>query.Text=term;
    quick.Children.Add(button);
   }
   DockPanel.SetDock(quick,Dock.Top);
   results.Background=Panel;
   results.Foreground=Ink;
   ScrollViewer.SetHorizontalScrollBarVisibility(results,ScrollBarVisibility.Disabled);
   var wrap=new FrameworkElementFactory(typeof(TextBlock));
   wrap.SetBinding(TextBlock.TextProperty,new System.Windows.Data.Binding("Display"));
   wrap.SetValue(TextBlock.TextWrappingProperty,TextWrapping.Wrap);
   wrap.SetValue(TextBlock.MarginProperty,new Thickness(2,5,2,5));
   results.ItemTemplate=new DataTemplate{VisualTree=wrap};
   left.Children.Add(modes);
   left.Children.Add(hint);
   left.Children.Add(query);
   left.Children.Add(quick);
   left.Children.Add(results);
   root.Children.Add(left);

   var right=new Grid();
   Grid.SetColumn(right,1);
   right.RowDefinitions.Add(new RowDefinition{Height=GridLength.Auto});
   right.RowDefinitions.Add(new RowDefinition());
   right.RowDefinitions.Add(new RowDefinition{Height=new GridLength(180)});
   var bar=new DockPanel{Margin=new Thickness(0,0,0,8)};
   next.Content="Volgende stap ▶";
   previous.Content="◀ Vorige";
   locate.Content="Toon op kaart";
   locate.ToolTip="Laat de plek zien in de Guide en zet er een waypoint op in het spel";
   locate.Background=Gold;
   locate.FontWeight=FontWeights.SemiBold;
   foreach(var button in new[]{locate,next,previous})
   {
    button.Padding=new Thickness(12,5,12,5);
    button.Margin=new Thickness(8,0,0,0);
    DockPanel.SetDock(button,Dock.Right);
    bar.Children.Add(button);
   }
   title.FontSize=20;
   title.FontWeight=FontWeights.SemiBold;
   title.Foreground=Gold;
   title.TextWrapping=TextWrapping.Wrap;
   bar.Children.Add(title);
   right.Children.Add(bar);
   picture.Stretch=Stretch.Uniform;
   Grid.SetRow(picture,1);
   right.Children.Add(picture);
   var below=new StackPanel();
   steps.TextWrapping=TextWrapping.Wrap;
   steps.Margin=new Thickness(0,8,0,8);
   stock.TextWrapping=TextWrapping.Wrap;
   stock.Foreground=Muted;
   stock.FontSize=12;
   below.Children.Add(steps);
   below.Children.Add(stock);
   var scroll=new ScrollViewer{Content=below,VerticalScrollBarVisibility=ScrollBarVisibility.Auto};
   Grid.SetRow(scroll,2);
   right.Children.Add(scroll);
   root.Children.Add(right);
   Window.Content=root;

   query.TextChanged+=(sender,args)=>Search();
   buy.Checked+=(sender,args)=>Search();
   gather.Checked+=(sender,args)=>Search();
   results.SelectionChanged+=(sender,args)=>{ page=0; Render(); };
   previous.Click+=(sender,args)=>{ page--; Render(); };
   next.Click+=(sender,args)=>{ page++; Render(); };
   locate.Click+=(sender,args)=>Locate();
   Window.PreviewKeyDown+=(sender,args)=>{ if(args.Key==Key.Escape) { Window.Close(); args.Handled=true; } };
  }

  private static string Plain(string value) { return value.ToLowerInvariant().Replace('-',' ').Trim(); }

  // An exact item name wins; otherwise every typed word must start a word of the name.
  private static List<string> Named(string part,IEnumerable<string> names)
  {
   var exact=names.Where(n=>Plain(n)==part).ToList();
   if(exact.Count>0) return exact;
   var terms=part.Split(new[]{' '},StringSplitOptions.RemoveEmptyEntries);
   return names.Where(n=>{
    var words=Plain(n).Split(' ');
    return terms.All(t=>words.Any(w=>w.StartsWith(t,StringComparison.Ordinal)));
   }).ToList();
  }

  // "salt, pepper", "salt and pepper" and "salt pepper" all mean two things; "nuka cola" stays one.
  internal static List<string> Parts(string text,IEnumerable<string> names)
  {
   var parts=new List<string>();
   var split=Plain(text).Split(new[]{",","&","+"," and "," en "},StringSplitOptions.RemoveEmptyEntries);
   foreach(var piece in split.Select(p=>p.Trim()).Where(p=>p.Length>0))
   {
    if(Named(piece,names).Count>0) parts.Add(piece);
    else parts.AddRange(piece.Split(new[]{' '},StringSplitOptions.RemoveEmptyEntries));
   }
   return parts;
  }

  internal static List<ShopResult> Find(IEnumerable<Shop> shops,string text)
  {
   var every=shops.SelectMany(s=>s.Items).Distinct().ToList();
   var parts=Parts(text,every);
   var wanted=parts.Select(p=>new HashSet<string>(Named(p,every))).ToList();
   var found=new List<ShopResult>();
   foreach(var shop in shops)
   {
    var matches=new List<string>();
    int chance=100;
    bool all=parts.Count>0;
    foreach(var set in wanted)
    {
     var here=shop.Items.Where(set.Contains).OrderByDescending(i=>Odds(shop,i)).ToList();
     if(here.Count==0) { all=false; break; }
     chance=Math.Min(chance,Odds(shop,here[0]));
     matches.AddRange(here);
    }
    var who=Plain(shop.Name+" "+shop.Place);
    bool named=parts.All(p=>who.Contains(p));
    if(all) found.Add(new ShopResult{Shop=shop,Matches=matches.Distinct().ToList(),Chance=chance});
    else if(named) found.Add(new ShopResult{Shop=shop,Matches=new List<string>(),Chance=0});
   }
   // most reliable stock first, then specialists, then the shortest walk from The Whitespring
   return found.OrderByDescending(r=>r.Chance)
       .ThenByDescending(r=>(double)r.Matches.Count/r.Shop.Items.Count)
       .ThenByDescending(r=>r.Shop.Whitespring).ThenBy(r=>r.Shop.Meters).ThenBy(r=>r.Shop.Name).ToList();
  }

  private static int Odds(Shop shop,string item)
  {
   int percent;
   return shop.Odds!=null&&shop.Odds.TryGetValue(item,out percent)?percent:0;
  }

  internal static List<PickupResult> Gather(PickupData data,string text)
  {
   var parts=Parts(text,data.Items.Keys);
   var places=new Dictionary<int,Dictionary<int,List<Spot>>>();
   for(int number=0;number<parts.Count;number++)
    foreach(var item in Named(parts[number],data.Items.Keys))
     foreach(var set in data.Items[item])
     {
      if(!places.ContainsKey(set.Place)) places[set.Place]=new Dictionary<int,List<Spot>>();
      if(!places[set.Place].ContainsKey(number)) places[set.Place][number]=new List<Spot>();
      places[set.Place][number].AddRange(set.Points.Select(p=>new Spot{Item=item,X=p[0],Y=p[1],Z=p[2]}));
     }
   return places.Select(pair=>new PickupResult{
       Place=data.Places[pair.Key],Parts=pair.Value.Count,Least=pair.Value.Values.Min(v=>v.Count),
       Spots=Walk(data.Places[pair.Key],pair.Value.Values.SelectMany(v=>v).ToList())})
    .OrderByDescending(r=>r.Parts).ThenByDescending(r=>r.Spots.Count).ThenByDescending(r=>r.Least)
    .ThenBy(r=>r.Place.Name).Take(25).ToList();
  }

  // nearest-next order starting where you arrive; a floor difference counts triple
  private static List<Spot> Walk(PickupPlace place,List<Spot> open)
  {
   var route=new List<Spot>();
   double x=place.Start[0],y=place.Start[1],z=place.Start[2];
   while(open.Count>0)
   {
    var best=open.OrderBy(s=>(s.X-x)*(s.X-x)+(s.Y-y)*(s.Y-y)+9*(s.Z-z)*(s.Z-z)).First();
    open.Remove(best);
    route.Add(best);
    x=best.X; y=best.Y; z=best.Z;
   }
   return route;
  }

  private static string Compass(double dx,double dy)
  {
   string[] names={"oost (E)","noordoost (NE)","noord (N)","noordwest (NW)","west (W)","zuidwest (SW)","zuid (S)","zuidoost (SE)"};
   int slice=(int)Math.Round(Math.Atan2(dy,dx)/(Math.PI/4));
   return names[(slice+8)%8];
  }

  internal static List<string> Directions(PickupResult result)
  {
   var lines=new List<string>();
   double x=result.Place.Start[0],y=result.Place.Start[1],z=result.Place.Start[2];
   for(int i=0;i<result.Spots.Count;i++)
   {
    var spot=result.Spots[i];
    double flat=Math.Sqrt((spot.X-x)*(spot.X-x)+(spot.Y-y)*(spot.Y-y))/70,height=(spot.Z-z)/70;
    string line=(i+1)+". "+spot.Item+": ";
    line+=flat<1.5?"vlak bij het vorige punt":"±"+Math.Round(flat)+" m naar "+Compass(spot.X-x,spot.Y-y);
    if(height>2) line+=", "+Math.Round(height)+" m HOGER";
    if(height<-2) line+=", "+Math.Round(-height)+" m LAGER";
    lines.Add(line);
    x=spot.X; y=spot.Y; z=spot.Z;
   }
   return lines;
  }

  private ImageSource Draw(PickupResult result)
  {
   var place=result.Place;
   var visual=new DrawingVisual();
   var items=result.Spots.Select(s=>s.Item).Distinct().ToList();
   Func<double,double,Point> screen=(px,py)=>new Point((px-place.MinX)/place.Span*900,900-(py-place.MinY)/place.Span*900);
   using(var context=visual.RenderOpen())
   {
    context.DrawImage(Picture(pickupArchive,place.Image),new Rect(0,0,900,900));
    var from=screen(place.Start[0],place.Start[1]);
    var last=from;
    var line=new Pen(new SolidColorBrush(Color.FromArgb(120,246,239,220)),2){DashStyle=DashStyles.Dash};
    foreach(var spot in result.Spots)
    {
     var point=screen(spot.X,spot.Y);
     context.DrawLine(line,last,point);
     last=point;
    }
    context.DrawEllipse(Start,new Pen(Dark,3),from,11,11);
    Label(context,place.StartLabel,new Point(Math.Min(from.X+13,900-Format(place.StartLabel,16,Start).Width-8),from.Y+4),16,Start);
    // shakers often sit side by side: push covered dots aside so every number stays readable
    var placed=new List<Point>();
    foreach(var spot in result.Spots)
    {
     var point=screen(spot.X,spot.Y);
     for(int tries=1;tries<40 && placed.Any(p=>(p-point).Length<24);tries++)
     {
      var origin=screen(spot.X,spot.Y);
      double angle=tries*2.4,reach=14+tries*2.5;
      point=new Point(origin.X+Math.Cos(angle)*reach,origin.Y+Math.Sin(angle)*reach);
     }
     placed.Add(point);
    }
    for(int i=result.Spots.Count-1;i>=0;i--)
    {
     var spot=result.Spots[i];
     var point=placed[i];
     context.DrawLine(new Pen(Ink,1),screen(spot.X,spot.Y),point);
     context.DrawEllipse(Colours[items.IndexOf(spot.Item)%Colours.Length],new Pen(Dark,2),point,13,13);
     var number=Format((i+1).ToString(),14,Dark);
     context.DrawText(number,new Point(point.X-number.Width/2,point.Y-number.Height/2));
    }
    for(int i=0;i<items.Count;i++) Label(context,"● "+items[i],new Point(12,12+i*30),19,Colours[i%Colours.Length]);
    Label(context,"N ▲",new Point(840,12),19,Ink);
   }
   var bitmap=new RenderTargetBitmap(900,900,96,96,PixelFormats.Pbgra32);
   bitmap.Render(visual);
   return bitmap;
  }

  private static FormattedText Format(string text,double size,Brush colour)
  {
   return new FormattedText(text,CultureInfo.InvariantCulture,FlowDirection.LeftToRight,
       new Typeface(new FontFamily("Segoe UI"),FontStyles.Normal,FontWeights.Bold,FontStretches.Normal),size,colour);
  }

  private static void Label(DrawingContext context,string text,Point at,double size,Brush colour)
  {
   var shown=Format(text,size,colour);
   context.DrawRoundedRectangle(Dark,null,new Rect(at.X-5,at.Y-2,shown.Width+10,shown.Height+4),5,5);
   context.DrawText(shown,at);
  }

  // the selected result as a map position, or null when the game files give none
  private PlacePoint Position(out string name,out string detail)
  {
   var found=results.SelectedItem as PickupResult;
   var shop=results.SelectedItem as ShopResult;
   var key=found!=null?found.Place.Name:shop!=null?shop.Shop.Place:null;
   name=detail="";
   PlacePoint point;
   if(key==null||!places.TryGetValue(key,out point)) return null;
   bool inside=key.StartsWith("Binnen: ",StringComparison.Ordinal);
   name=inside?"Ingang "+key.Substring(8):shop!=null?point.Near:key;
   detail=(shop!=null?"Verkoper: "+shop.Shop.Name+" ("+shop.Shop.Place+").":found.Counts+".")+
       (inside?" De ingang is bij "+point.Near+". Binnen volg je de plattegrond uit 'Waar vind ik?'.":"");
   return point;
  }

  internal void Locate()
  {
   string name,detail;
   var point=Position(out name,out detail);
   if(point!=null && ShowOnMap!=null) ShowOnMap(name,point.X,point.Y,detail);
  }

  private void Search()
  {
   if(gather.IsChecked==true)
   {
    var gathered=Gather(pickups,query.Text);
    foreach(var entry in gathered)
    {
     PlacePoint point;
     if(entry.Place.Name.StartsWith("Binnen: ",StringComparison.Ordinal) && places.TryGetValue(entry.Place.Name,out point))
      entry.Near=point.Near;
    }
    results.ItemsSource=gathered;
   }
   else results.ItemsSource=Find(shops,query.Text);
   results.SelectedIndex=results.Items.Count>0?0:-1;
   if(results.Items.Count>0) results.ScrollIntoView(results.SelectedItem);
   page=0;
   Render();
  }

  private void Render()
  {
   var found=results.SelectedItem as PickupResult;
   var result=results.SelectedItem as ShopResult;
   previous.Visibility=next.Visibility=gather.IsChecked==true?Visibility.Collapsed:Visibility.Visible;
   string placeName,placeDetail;
   locate.IsEnabled=Position(out placeName,out placeDetail)!=null;
   if(found!=null)
   {
    title.Text=found.Place.Name+" · "+found.Counts;
    picture.Source=Draw(found);
    steps.Text=(found.Place.StartLabel=="Ingang"?"Begin bij de ingang van dit gebouw"+(found.Near==null?".":". Het gebouw vind je bij "+found.Near+".")+
        " Klik 'Toon op kaart' voor de weg ernaartoe.":"Fast travel naar "+found.Place.Name+". Begin bij de blauwe stip.")+
        " Boven op het plaatje is noord.\n"+String.Join("\n",Directions(found).ToArray());
    stock.Text="Vaste vindplaatsen uit je spelbestanden. Leeg? Dan heb jij of iemand anders het net gepakt, probeer de volgende plek. "+
        "Koelkasten en keukenkastjes in de buurt kunnen extra bevatten.";
    return;
   }
   if(result==null)
   {
    title.Text="Niets gevonden";
    steps.Text=gather.IsChecked==true?"Geen vaste vindplaats bekend. Probeer 'Kopen' of een korter woord."
        :"Geen verkoper die dit allemaal heeft. Probeer 'Oprapen / plukken' of een korter woord.";
    stock.Text="";
    picture.Source=null;
    previous.IsEnabled=next.IsEnabled=false;
    return;
   }
   var pages=result.Shop.Pages;
   page=Math.Max(0,Math.Min(page,pages.Count-1));
   var current=pages[page];
   title.Text=result.Shop.Name+" · "+current.Title;
   steps.Text=(result.Matches.Count>0&&result.Chance<60?"LET OP: deze verkoper heeft het vaak niet. Kijk ook bij 'Oprapen / plukken'.\n":"")+
       String.Join("\n",current.Text.ToArray());
   stock.Text=(result.Matches.Count>0?String.Join(" · ",result.Matches.Select(result.Describe).ToArray()):
       "Kan verkopen: "+String.Join(", ",result.Shop.Items.ToArray()))+
       "\nKansen zijn geschat uit je spelbestanden, per nieuwe voorraad.";
   previous.IsEnabled=page>0;
   next.IsEnabled=page<pages.Count-1;
   picture.Source=String.IsNullOrEmpty(current.Image)?null:Picture(shopArchive,current.Image);
  }

  internal static List<string> ItemNames()
  {
   var shopNames=Json<List<Shop>>(Load("ShopData"),"shops.json").SelectMany(s=>s.Items);
   return Json<PickupData>(Load("PickupData"),"pickups.json").Items.Keys.Union(shopNames).ToList();
  }

  // opened from a challenge: show where to pick the item up, or who sells it
  internal void Ask(string item)
  {
   query.Text=item;
   if(Gather(pickups,item).Count>0) gather.IsChecked=true;
   else buy.IsChecked=true;
  }

  internal string Verify()
  {
   var bubbles=results.Items.Cast<ShopResult>().FirstOrDefault();
   if(bubbles==null||bubbles.Shop.Name!="Bubbles"||bubbles.Matches[0]!="Nuka-Cola"||bubbles.Chance<95) throw new Exception("Nuka-Cola must lead to Bubbles");
   if(picture.Source==null||bubbles.Shop.Pages.Count<2||!next.IsEnabled) throw new Exception("Bubbles route pages");
   for(int index=1;index<bubbles.Shop.Pages.Count;index++) { page=index; Render(); if(picture.Source==null) throw new Exception("Route picture"); }
   foreach(var shop in shops)
    foreach(var sheet in shop.Pages)
     if(!String.IsNullOrEmpty(sheet.Image)) using(var stream=Entry(shopArchive,sheet.Image)) { if(stream.Length==0) throw new Exception("Empty picture"); }
   query.Text="salt and pepper";
   var may=results.Items.Cast<ShopResult>().First();
   if(may.Shop.Name!="May"||may.Chance<95) throw new Exception("Reliable salt and pepper vendor");
   gather.IsChecked=true;
   var spots=results.Items.Cast<PickupResult>().First();
   if(spots.Parts!=2||spots.Spots.Count<8||picture.Source==null) throw new Exception("Salt and pepper spots");
   if(Directions(spots).Count!=spots.Spots.Count) throw new Exception("Directions");
   foreach(var place in pickups.Places) using(var stream=Entry(pickupArchive,place.Image)) { if(stream.Length==0) throw new Exception("Empty plan"); }
   query.Text="--zzz unknown--";
   if(results.Items.Count!=0||picture.Source!=null) throw new Exception("Unknown product");
   buy.IsChecked=true;
   query.Text="nuka cola";
   return "OK: "+shops.Count+" shops, "+pickups.Items.Count+" gatherable items, salt+pepper: "+spots.Place.Name+" "+spots.Counts;
  }

  internal void Snapshot(string path,string text,bool pickup)
  {
   var root=(FrameworkElement)Window.Content;
   var size=new Size(1100,760);
   var surface=new Border{Background=Back,Width=size.Width,Height=size.Height};
   Window.Content=null;
   System.Windows.Documents.TextElement.SetForeground(surface,Ink);
   System.Windows.Documents.TextElement.SetFontSize(surface,15);
   surface.Child=root;
   if(pickup) gather.IsChecked=true;
   query.Text=text;
   surface.Measure(size);
   surface.Arrange(new Rect(size));
   surface.UpdateLayout();
   var bitmap=new RenderTargetBitmap((int)size.Width,(int)size.Height,96,96,PixelFormats.Pbgra32);
   bitmap.Render(surface);
   var encoder=new PngBitmapEncoder();
   encoder.Frames.Add(BitmapFrame.Create(bitmap));
   using(var stream=File.Create(path)) encoder.Save(stream);
   surface.Child=null;
   Window.Content=root;
  }
 }
}
