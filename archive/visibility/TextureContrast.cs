using System;
using System.IO;

internal static class TextureContrast
{
    private static readonly int[][] S = {
        new[] {255,186,99,40,9}, new[] {208,161,255,36,9},
        new[] {255,211,95,34,8}, new[] {125,226,255,43,9},
        new[] {255,167,119,38,9}, new[] {157,255,210,56,11},
        new[] {255,228,127,45,11}, new[] {201,255,137,47,10}
    };

    private static ushort[][] Build()
    {
        var result = new ushort[S.Length][];
        for (int p = 0; p < S.Length; p++)
        {
            result[p] = new ushort[65536];
            var color=S[p];
            for (int v = 0; v <= 65535; v++)
            {
                int r=((v>>11)&31)*255/31, g=((v>>5)&63)*255/63, b=(v&31)*255/31;
                int light=(54*r+183*g+19*b)>>8;
                int baseLight=Math.Min(255,(light*120)/100+color[4]);
                r=Math.Min(255,(r*(100-color[3])+baseLight*color[0]*color[3]/255)/100+color[4]);
                g=Math.Min(255,(g*(100-color[3])+baseLight*color[1]*color[3]/255)/100+color[4]);
                b=Math.Min(255,(b*(100-color[3])+baseLight*color[2]*color[3]/255)/100+color[4]);
                result[p][v]=(ushort)(((r*31+127)/255<<11)|((g*63+127)/255<<5)|((b*31+127)/255));
            }
        }
        return result;
    }

    private static void Main()
    {
        var table=Build();
        using(var input=new BinaryReader(Console.OpenStandardInput()))
        using(var output=new BinaryWriter(Console.OpenStandardOutput()))
        {
            while(true)
            {
                int length;
                try { length=input.ReadInt32(); } catch(EndOfStreamException) { return; }
                int format=input.ReadInt32(), palette=input.ReadInt32();
                int stride=format==71||format==72?8:16;
                if(length<=0||length%stride!=0||palette<0||palette>=table.Length) throw new InvalidDataException();
                var data=input.ReadBytes(length);
                if(data.Length!=length) throw new EndOfStreamException();
                for(int i=stride-8;i<length;i+=stride)
                {
                    int c0=data[i]|data[i+1]<<8, c1=data[i+2]|data[i+3]<<8;
                    int a=table[palette][c0], b=table[palette][c1];
                    if(stride==8 && (c0>c1)!=(a>b))
                    {
                        if(a!=b)
                        {
                            if(a>b) { a=b; }
                            else { a=Math.Min(65535,b+1); if(a==b) b--; }
                        }
                        else if(c0>c1)
                        {
                            if(a<65535) a++; else b--;
                        }
                    }
                    if(stride==8 && (c0>c1)!=(a>b)) throw new InvalidDataException("BC1 alpha mode changed");
                    data[i]=(byte)a; data[i+1]=(byte)(a>>8);
                    data[i+2]=(byte)b; data[i+3]=(byte)(b>>8);
                }
                output.Write(data);
                output.Flush();
            }
        }
    }
}
