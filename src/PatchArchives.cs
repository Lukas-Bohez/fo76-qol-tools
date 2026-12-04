using System;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.RegularExpressions;

namespace AppalachiaGuide
{
 internal static class PatchArchives
 {
  private static readonly string Game = (Environment.GetEnvironmentVariable("FO76_DIR")
      ?? @"C:\Program Files (x86)\Steam\steamapps\common\Fallout76");
  private const string StockPrefix="SeventySix - ";
  private static readonly Regex ArchiveRow=new Regex(
      @"^(sResourceArchive2List[ \t]*=[ \t]*)([^\r\n]+)",RegexOptions.IgnoreCase|RegexOptions.Multiline);
  private static readonly Encoding IniBytes=Encoding.GetEncoding(28591);

  private static string[] Names(string ini)
  {
   var rows=ArchiveRow.Matches(ini);
   if(rows.Count!=1) throw new InvalidDataException("Expected one game archive list.");
   return rows[0].Groups[2].Value.Split(',').Select(name=>name.Trim())
      .Where(name=>name.Length>0).ToArray();
  }

  private static string SetNames(string ini,string[] names)
  {
   Names(ini);
   return ArchiveRow.Replace(ini,m=>m.Groups[1].Value+String.Join(", ",names),1);
  }

  internal static string Merge(string stock,string custom)
  {
   var official=Names(stock);
   if(official.Length==0 || official.Any(name=>!name.StartsWith(StockPrefix,StringComparison.OrdinalIgnoreCase)))
    throw new InvalidDataException("Steam's archive list contains an unexpected entry.");
   var mods=Names(custom).Where(name=>!name.StartsWith(StockPrefix,StringComparison.OrdinalIgnoreCase));
   var combined=official.Concat(mods).ToArray();
   if(combined.Length!=combined.Distinct(StringComparer.OrdinalIgnoreCase).Count())
    throw new InvalidDataException("Duplicate archive names detected.");
   return SetNames(custom,combined);
  }

  private static void ValidatePaths(string ini)
  {
   foreach(var name in Names(ini))
   {
    if(name!=Path.GetFileName(name)||!File.Exists(Path.Combine(Game,"Data",name)))
     throw new FileNotFoundException("Missing archive: "+name);
   }
  }

  private static bool Update(string path,string before,string after,string stamp)
  {
   if(String.Equals(before,after,StringComparison.Ordinal)) return false;
   if(File.ReadAllText(path,IniBytes)!=before) throw new IOException("The INI changed during the check.");
   string temp=path+"."+Guid.NewGuid().ToString("N")+".tmp";
   try
   {
    File.WriteAllText(temp,after,IniBytes);
    File.Replace(temp,path,path+".before-archive-sync-"+stamp+".bak");
   }
   finally { if(File.Exists(temp)) File.Delete(temp); }
   return true;
  }

  internal static string Sync()
  {
   if(Process.GetProcessesByName("Fallout76").Length!=0)
    return "Quit Fallout 76 before syncing the archive list.";
   string profile=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments),"My Games","Fallout 76");
   string basePath=Path.Combine(profile,"Fallout76.ini");
   string customPath=Path.Combine(profile,"Fallout76Custom.ini");
   string stock=File.ReadAllText(Path.Combine(Game,"Fallout76.ini"),IniBytes);
   string custom=File.ReadAllText(customPath,IniBytes);
   string playerBase=File.ReadAllText(basePath,IniBytes);
   string merged=Merge(stock,custom);
   string updatedBase=SetNames(playerBase,Names(stock));
   ValidatePaths(merged);
   var stamp=DateTime.Now.ToString("yyyyMMdd-HHmmss-fff");
   bool changed=Update(basePath,playerBase,updatedBase,stamp);
   if(Update(customPath,custom,merged,stamp)) changed=true;
   return changed?"Steam’s archive list has been synced. Backups are in the Fallout 76 profile folder.":
       "All official patch archives and active mod files are present.";
  }
 }
}
