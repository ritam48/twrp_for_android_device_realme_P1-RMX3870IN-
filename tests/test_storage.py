#!/usr/bin/env python3
from pathlib import Path
import re, subprocess, textwrap, tempfile
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from build import source_changes, ROOT, DEFAULT
import argparse

parser = argparse.ArgumentParser(
    description="Simulate storage switching in the pinned TWRP sources with a fake card."
)
parser.add_argument("--checkout", type=Path, default=Path(DEFAULT))
p = parser.parse_args().checkout.expanduser().resolve()
_, after = source_changes(p)
fstab = (ROOT / "recovery.fstab").read_text()
rows = [l for l in fstab.splitlines() if l.startswith("/dev/block/mmc")]
assert len(rows) == 1
block, point, fs, flags, tw = rows[0].split()
assert (block, point, fs) == ("/dev/block/mmcblk0p1", "/external_sd", "vfat")
a = after["bootable/recovery/partition.cpp"].decode()
b = after["bootable/recovery/partitionmanager.cpp"].decode()
c = (p / "bootable/recovery/gui/partitionlist.cpp").read_text()
d = (p / "bootable/recovery/data.cpp").read_text()


def part(s, start, end):
    return s[s.index(start) : s.index(end, s.index(start))]


def fn(s, start):
    return part(s, start, "\n}") + "\n}\n"


def clause(s, anchor):
    return part(s, "case TWFLAG_" + anchor + ":", "break;") + "break;\n"


code = r"""
#include <bits/stdc++.h>
#include <sys/mount.h>
using namespace std;
#define LOGERR(...) assert(false)
#define LOGINFO(...) ((void)0)
struct TWFunc { static void Strip_Quotes(char*){} static string Check_For_TwrpFolder(){return "/TWRP";} static string Get_Root_Path(string f){return f.substr(0,f.find('/',1));} };
"""
code += part(a, "struct flag_list {", "TWPartition::TWPartition()")
code += """
const string TW_BACKUPS_FOLDER_VAR="tw_backups_folder", TW_ZIP_LOCATION_VAR="tw_zip_location";
struct DataManager {
 static map<string,string> dm;
 static string GetCurrentStoragePath(){return dm["tw_storage_path"];}
 static void SetValue(string k,string v,int x=0){dm[k]=v;if(k=="tw_storage_path")SetBackupFolder();}
 static void GetValue(string k,string& v){v=dm[k];}
 static void SetBackupFolder();
};
map<string,string> DataManager::dm={{"device_id","test"},{"tw_storage_path","/data/media/0"}};
void gui_err(string){assert(false);}
struct TWPartition {
 bool Can_Be_Wiped=true,Wipe_Available_in_GUI=true,Can_Be_Backed_Up=false,Removable=false,Is_Storage=false,Ignore_Blkid=false,Mount_Read_Only=false,Has_Data_Media=false;
 string Display_Name,Storage_Name,Mount_Options,Storage_Path,Mount_Point,Symlink_Mount_Point;
 unsigned long long Free=0;
 unsigned long Mount_Flags=0;
 bool present=true,mounted=false;
 bool Is_Mounted(){return mounted;}
 bool Mount(bool){return mounted=present;}
 bool Update_Size(bool){if(!mounted)return false; Free=1234ULL*1048576;return true;}
 void Process_TW_Flags(char*,bool,int);
 void Process_FS_Flags(const char*);
 void Apply_TW_Flag(unsigned flag,const char* str,bool val){
 switch(flag){
"""
for anchor in [
    "BACKUP",
    "DISPLAY",
    "CANBEWIPED",
    "IGNOREBLKID",
    "REMOVABLE",
    "STORAGE",
    "STORAGENAME",
    "WIPEINGUI",
]:
    code += clause(a, anchor)
code += "default:assert(false);}}\n};\n"
code += fn(a, "void TWPartition::Process_TW_Flags(") + fn(a, "void TWPartition::Process_FS_Flags(")
code += """
struct PartitionList{string Mount_Point,Display_Name;int selected;};
struct Manager{
 vector<TWPartition*> Partitions;
 TWPartition* Find_Partition_By_Path(string k){for(auto* p:Partitions)if(p->Storage_Path==k)return p;return nullptr;}
 int Fstab_Processed(){return 1;}
 void storage(vector<PartitionList>* Partition_List){
 vector<TWPartition*>::iterator iter;
"""
code += part(
    b,
    "char free_space[255];\n\t\tstring Current_Storage = DataManager::GetCurrentStoragePath();",
    '} else if (ListType == "backup")',
)
code += "}} PartitionManager;\n" + fn(d, "void DataManager::SetBackupFolder()")
code += """
void choose(vector<PartitionList>& mList,int item_selected){
 int mUpdate=0,listSize=mList.size();
 string mVariable="tw_storage_path";
"""
code += part(
    c,
    "int i;\n\t\t\t\tstd::string str = mList.at(item_selected).Mount_Point;",
    '} else {\n\t\t\t\tif (ListType == "flashimg")',
)
code += "}\n"
code += """
int main(int argc,char** argv){
 TWPartition in,sd;
 in.Storage_Name="Internal Storage";in.Is_Storage=true;in.Storage_Path="/data/media/0";
 sd.Storage_Path=sd.Mount_Point="/external_sd";
 sd.Process_FS_Flags(argv[1]);sd.Process_TW_Flags(argv[2],true,2);
 assert(sd.Is_Storage&&sd.Removable&&!sd.Wipe_Available_in_GUI&&!sd.Can_Be_Wiped&&!sd.Can_Be_Backed_Up&&sd.Ignore_Blkid);
 assert(!sd.Mount_Read_Only&&sd.Mount_Flags==(MS_NOSUID|MS_NODEV|MS_NOEXEC|MS_NOATIME));
 assert(sd.Storage_Name=="MicroSD"&&sd.Mount_Options=="umask=0077");
 PartitionManager.Partitions={&in,&sd};
 vector<PartitionList> list;PartitionManager.storage(&list);
 assert(list.size()==2&&list[0].selected==1&&list[1].Mount_Point=="/external_sd");
 sd.present=false;choose(list,1);
 assert(DataManager::GetCurrentStoragePath()=="/data/media/0");
 sd.present=true;choose(list,1);
 assert(DataManager::dm["tw_backups_folder"]=="/external_sd/TWRP/BACKUPS/test");
 assert(DataManager::dm["tw_zip_location"]=="/external_sd");
 assert(DataManager::dm["tw_storage_free_size"]=="1234"&&list[1].selected==1);
 cout<<"PASS  TWRP flag parsing, mount flags, storage list, failed mount, selection, free space, backup directory, ZIP path (mock storage)"<<endl;
}
"""
with tempfile.TemporaryDirectory() as tmp:
    cf = Path(tmp) / "h.cpp"
    cf.write_text(code)
    r = subprocess.run(
        ["g++", "-std=c++17", str(cf), "-o", tmp + "/test"], capture_output=True, text=True
    )
    if r.returncode:
        raise RuntimeError(r.stderr[:780])
    subprocess.run([tmp + "/test", flags, tw], check=True)
