"""הבדיקות רצות בלי אינטרנט ובלי ספריית ההורדה: רק הקוד שלנו."""
import enum, os, sys, types
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "pipeline"))
u = types.ModuleType("il_supermarket_scarper.utils")
u.DumpFolderNames = enum.Enum("DumpFolderNames", {k: k for k in ("SHUFERSAL", "RAMI_LEVY")})
sys.modules.setdefault("il_supermarket_scarper", types.ModuleType("il_supermarket_scarper"))
sys.modules["il_supermarket_scarper.utils"] = u
