//+------------------------------------------------------------------+
//|                        SMC_EA.mq5                                |
//|          Smart Money Concepts EA — BOS/CHoCH + OB Retracement    |
//|                                                                  |
//|  v2.000 ULTIMATE + Soft Reversal Pro         |
//|   - After N counter-swing breaks: soft reversal triggers        |
//|   - Invalidates OBs from old direction                          |
//|   - Bypasses bias filter for soft reversal OBs                  |
//|   - Stores & trades OBs in NEW direction                        |
//|   - Reduced displacement for soft reversal OBs (configurable)   |
//|   - UseSoftReversal=false → identical to v1.741 baseline        |
//+------------------------------------------------------------------+
#property copyright "SMC EA"
#property version   "2.000"
#property strict

#include <Trade\Trade.mqh>
#include <Trade\PositionInfo.mqh>

CTrade        trade;
CPositionInfo posInfo;

//--- Input Parameters
input group "=== Structure Detection ==="
input int    BiasLength              = 18;
input bool   UseBiasFilter           = true;
input int    SwingLength             = 20;
input int    InternalLength          = 3;

input group "=== Order Block Settings ==="
input int    OB_Lookback             = 40;
input bool   UseATRFilter            = true;
input int    ATR_Period              = 20;
input bool   OB_UseCloseMitigation   = true;
input int    OB_MinDisplacementPips  = 30;
input bool   UseOBSizeFilter         = true;
input double MinOBSizePips           = 3.0;
input double MaxOBSizePips           = 50.0;

input group "=== Trade Management ==="
input double RiskPercent             = 1.0;
input bool   UseDynamicSLTP          = true;
input int    SL_Pips                 = 10;
input int    TP_Pips                 = 30;
input int    OB_SL_BufferPips        = 3;
input double DynamicRR_Ratio         = 4.0;
input int    BE_Pips                 = 15;
input bool   UseBreakeven            = true;
input double TPHitThreshold          = 50.0;

input group "=== Retracement Trades ==="
input bool   UseRetracementTrades    = true;
input int    MinRetracementPips      = 20;
input double RetraceSL_ATR_Mult      = 3.0;
input double RetraceRR_Minimum       = 6.0;

input group "=== Soft Reversal Detection ==="
input bool   UseSoftReversal             = false;   // OFF = exact v1.741 baseline
input int    SoftReversalCount           = 5;       // Counter-swing breaks needed to trigger
input bool   SoftReversal_InvalidateOBs  = true;    // Flush OBs from old direction
input int    SoftRev_DisplacementPips    = 10;      // Reduced displacement for soft reversal OBs (0 = use normal)

input group "=== ULTIMATE Regime Engine ==="
input bool   UseUltimateRegimeEngine          = false; // OFF = original soft-reversal behavior unchanged
input int    Ultimate_MinReversalScore        = 3;     // Soft-reversal entries need this score
input bool   Ultimate_OnlyScoreSoftRevOBs     = true;  // Normal baseline OBs remain untouched
input bool   Ultimate_BlockLateSessionReversal= true;  // Avoid very late weak reversals
input int    Ultimate_MinSessionMinutes       = 15;    // Avoid first minutes of London/NY reversal entries
input int    Ultimate_MaxSessionMinutes       = 240;   // Avoid late-session reversal entries
input bool   Ultimate_RequireFreshDisplacement= true;  // SR OB must be displaced before retest
input bool   Ultimate_LogDebug                = true;

input group "=== Daily Limits ==="
input int    MaxTradesPerDay         = 1;
input int    MaxLossesPerDay         = 2;

input group "=== Execution Filters ==="
input bool   UseSpreadFilter         = true;
input double MaxSpreadPips           = 3.0;

input group "=== Session Filter ==="
input bool   UseAsianSession         = false;
input int    AsianStartGMT           = 0;
input int    AsianEndGMT             = 7;
input bool   UseLondonSession        = true;
input int    LondonStartGMT          = 7;
input int    LondonEndGMT            = 12;
input bool   UseNYSession            = true;
input int    NYStartGMT              = 13;
input int    NYEndGMT                = 18;
input bool   LogSessionDebug         = true;

input group "=== Restart / VPS Safety ==="
input bool   UsePersistentDailyState = true;

input group "=== Chart Visuals ==="
input bool   ShowVisuals             = true;
input bool   ShowSwingPivots         = true;
input bool   ShowInternalPivots      = true;
input bool   ShowBOSLines            = true;
input bool   ShowOBBoxes             = true;
input bool   ShowTradeMarkers        = true;
input color  SwingHighColor          = clrRed;
input color  SwingLowColor           = clrLime;
input color  InternalHighColor       = clrOrange;
input color  InternalLowColor        = clrAqua;
input color  SwingBOSColor           = clrWhite;
input color  InternalBOSColor        = clrGray;
input color  BullOBColor             = clrSeaGreen;
input color  BearOBColor             = clrFireBrick;
input color  EntryColor              = clrYellow;
input color  SLColor                 = clrRed;
input color  TPColor                 = clrLime;
input color  RetraceEntryColor       = clrMagenta;

input group "=== Magic & Misc ==="
input long   MagicNumber             = 202401;
input int    Slippage                = 3;

#define OBJ_PREFIX "SMC_"

struct DailyStats { datetime date; int tradesTotal; int lossCount; bool tpHitToday; };
struct SwingPoint { double price; datetime barTime; int barIndex; bool crossed; };
struct OrderBlock { double obHigh; double obLow; datetime obTime; int bias; bool valid; bool displaced; bool isSoftRevOB; };
struct OpenTradeInfo { ulong ticket; double intendedTPProfit; bool inUse; };

#define MAX_TRACKED_TRADES 8
OpenTradeInfo g_openTrades[MAX_TRACKED_TRADES];
DailyStats g_day;

#define MAX_PIVOTS 5
SwingPoint g_biasHighs[MAX_PIVOTS]; int g_biasHighCount=0;
SwingPoint g_biasLows[MAX_PIVOTS];  int g_biasLowCount=0;
int g_biasTrend=0;
SwingPoint g_swingHighs[MAX_PIVOTS]; int g_swingHighCount=0;
SwingPoint g_swingLows[MAX_PIVOTS];  int g_swingLowCount=0;
SwingPoint g_internalHighs[MAX_PIVOTS]; int g_internalHighCount=0;
SwingPoint g_internalLows[MAX_PIVOTS];  int g_internalLowCount=0;
int g_swingTrend=0; int g_internalTrend=0;
double g_lastInternalHighPrice=0.0; double g_lastInternalLowPrice=0.0;

#define MAX_OB 20
OrderBlock g_iOB[MAX_OB]; int g_iOB_count=0;
OrderBlock g_sOB[MAX_OB]; int g_sOB_count=0;

double g_pipValue=0.0; int g_atrHandle=INVALID_HANDLE; long g_objCounter=0;

// Soft reversal state
int  g_counterSwingCount=0;
bool g_softReversalActive=false;
int  g_softReversalDir=0;

//+------------------------------------------------------------------+
bool HourInWindow(int hour,int startHour,int endHour)
{ if(startHour==endHour)return true; if(startHour<endHour)return(hour>=startHour&&hour<endHour); return(hour>=startHour||hour<endHour); }

string StatePrefix() { return StringFormat("SMC_STATE_%s_%I64d_",_Symbol,MagicNumber); }

void SaveEAState()
{
   if(!UsePersistentDailyState) return;
   string p=StatePrefix();
   GlobalVariableSet(p+"date",(double)g_day.date);
   GlobalVariableSet(p+"tradesTotal",(double)g_day.tradesTotal);
   GlobalVariableSet(p+"lossCount",(double)g_day.lossCount);
   GlobalVariableSet(p+"tpHitToday",g_day.tpHitToday?1.0:0.0);
   for(int i=0;i<MAX_TRACKED_TRADES;i++)
   { string s=p+"track_"+IntegerToString(i)+"_"; GlobalVariableSet(s+"ticket",(double)g_openTrades[i].ticket); GlobalVariableSet(s+"tp",g_openTrades[i].intendedTPProfit); GlobalVariableSet(s+"inUse",g_openTrades[i].inUse?1.0:0.0); }
}

void LoadEAState()
{
   if(!UsePersistentDailyState)return; string p=StatePrefix();
   if(!GlobalVariableCheck(p+"date")){Print("Persistent state: none found.");return;}
   datetime savedDate=(datetime)GlobalVariableGet(p+"date"); datetime today=iTime(_Symbol,PERIOD_D1,0);
   if(savedDate!=today){PrintFormat("Persistent state: saved %s != today %s. Reset.",TimeToString(savedDate,TIME_DATE),TimeToString(today,TIME_DATE));ResetDay();SaveEAState();return;}
   g_day.date=savedDate;
   g_day.tradesTotal=GlobalVariableCheck(p+"tradesTotal")?(int)GlobalVariableGet(p+"tradesTotal"):0;
   g_day.lossCount=GlobalVariableCheck(p+"lossCount")?(int)GlobalVariableGet(p+"lossCount"):0;
   g_day.tpHitToday=GlobalVariableCheck(p+"tpHitToday")?(GlobalVariableGet(p+"tpHitToday")>0.0):false;
   for(int i=0;i<MAX_TRACKED_TRADES;i++)
   { string s=p+"track_"+IntegerToString(i)+"_"; g_openTrades[i].ticket=GlobalVariableCheck(s+"ticket")?(ulong)GlobalVariableGet(s+"ticket"):0; g_openTrades[i].intendedTPProfit=GlobalVariableCheck(s+"tp")?GlobalVariableGet(s+"tp"):0.0; g_openTrades[i].inUse=GlobalVariableCheck(s+"inUse")?(GlobalVariableGet(s+"inUse")>0.0):false; }
   PrintFormat("State loaded: trades=%d/%d losses=%d/%d tpHit=%s",g_day.tradesTotal,MaxTradesPerDay,g_day.lossCount,MaxLossesPerDay,g_day.tpHitToday?"true":"false");
}

bool IsBarInSession(datetime barTime)
{ MqlDateTime dt;TimeToStruct(barTime,dt); bool asian=UseAsianSession&&HourInWindow(dt.hour,AsianStartGMT,AsianEndGMT); bool london=UseLondonSession&&HourInWindow(dt.hour,LondonStartGMT,LondonEndGMT); bool ny=UseNYSession&&HourInWindow(dt.hour,NYStartGMT,NYEndGMT); return(asian||london||ny); }

//+------------------------------------------------------------------+
int OnInit()
{
   trade.SetExpertMagicNumber(MagicNumber);trade.SetDeviationInPoints(Slippage);trade.SetTypeFilling(ORDER_FILLING_IOC);
   g_pipValue=(_Digits==5||_Digits==3)?10.0*_Point:_Point;
   g_atrHandle=iATR(_Symbol,PERIOD_M5,ATR_Period);if(g_atrHandle==INVALID_HANDLE){Print("ATR fail");return INIT_FAILED;}
   g_biasHighCount=0;g_biasLowCount=0;g_swingHighCount=0;g_swingLowCount=0;g_internalHighCount=0;g_internalLowCount=0;
   g_lastInternalHighPrice=0;g_lastInternalLowPrice=0;g_counterSwingCount=0;g_softReversalActive=false;g_softReversalDir=0;
   for(int i=0;i<MAX_TRACKED_TRADES;i++){g_openTrades[i].ticket=0;g_openTrades[i].intendedTPProfit=0;g_openTrades[i].inUse=false;}
   ZeroMemory(g_day);ResetDay();LoadEAState();CleanAllObjects();WarmupStructure();
   PrintFormat("SMC EA v2.000 ULTIMATE+SoftRev. Magic=%I64d SoftRev=%s(count=%d disp=%d) Ultimate=%s score=%d bias=%d swing=%d int=%d",
               MagicNumber,UseSoftReversal?"ON":"OFF",SoftReversalCount,SoftRev_DisplacementPips,
               UseUltimateRegimeEngine?"ON":"OFF",Ultimate_MinReversalScore,g_biasTrend,g_swingTrend,g_internalTrend);
   return INIT_SUCCEEDED;
}

void OnDeinit(const int reason){SaveEAState();if(g_atrHandle!=INVALID_HANDLE)IndicatorRelease(g_atrHandle);CleanAllObjects();ChartRedraw();}

//+------------------------------------------------------------------+
void WarmupStructure()
{
   int t=iBars(_Symbol,PERIOD_M5);int w=MathMin(t-1,2*BiasLength+1+200);int bf=0,sf=0,nf=0;
   for(int i=w;i>=BiasLength;i--)if(WarmupCheckPivot(i,BiasLength,false,true))bf++;
   for(int i=w;i>=SwingLength;i--){if(!IsBarInSession(iTime(_Symbol,PERIOD_M5,i)))continue;if(WarmupCheckPivot(i,SwingLength,false,false))sf++;}
   for(int i=w;i>=InternalLength;i--){if(!IsBarInSession(iTime(_Symbol,PERIOD_M5,i)))continue;if(WarmupCheckPivot(i,InternalLength,true,false))nf++;}
   WarmupResolveTrends();PrintFormat("Warmup: bias=%d(%d) swing=%d(%d) int=%d(%d)",bf,g_biasTrend,sf,g_swingTrend,nf,g_internalTrend);
}

bool WarmupCheckPivot(int sh,int sz,bool internal,bool isBias)
{
   int t=iBars(_Symbol,PERIOD_M5);if(sh-sz<0||sh+sz>=t)return false;double pH=iHigh(_Symbol,PERIOD_M5,sh),pL=iLow(_Symbol,PERIOD_M5,sh);bool isH=true,isL=true;
   for(int i=sh-sz;i<=sh+sz;i++){if(i==sh)continue;if(iHigh(_Symbol,PERIOD_M5,i)>=pH)isH=false;if(iLow(_Symbol,PERIOD_M5,i)<=pL)isL=false;if(!isH&&!isL)return false;}if(!isH&&!isL)return false;
   SwingPoint p;p.price=isL?pL:pH;p.barTime=iTime(_Symbol,PERIOD_M5,sh);p.barIndex=t-1-sh;p.crossed=false;
   if(isBias){if(isL)PushPivot(g_biasLows,g_biasLowCount,p);else PushPivot(g_biasHighs,g_biasHighCount,p);}
   else if(internal){if(isL){PushPivot(g_internalLows,g_internalLowCount,p);g_lastInternalLowPrice=p.price;}else{PushPivot(g_internalHighs,g_internalHighCount,p);g_lastInternalHighPrice=p.price;}}
   else{if(isL)PushPivot(g_swingLows,g_swingLowCount,p);else PushPivot(g_swingHighs,g_swingHighCount,p);}return true;
}

void WarmupResolveTrends()
{
   double c=iClose(_Symbol,PERIOD_M5,1);
   for(int i=0;i<g_biasHighCount;i++){if(g_biasHighs[i].crossed)continue;if(c>g_biasHighs[i].price){g_biasHighs[i].crossed=true;g_biasTrend=1;for(int k=0;k<g_biasHighCount;k++)if(!g_biasHighs[k].crossed&&c>g_biasHighs[k].price)g_biasHighs[k].crossed=true;}}
   for(int i=0;i<g_biasLowCount;i++){if(g_biasLows[i].crossed)continue;if(c<g_biasLows[i].price){g_biasLows[i].crossed=true;g_biasTrend=-1;for(int k=0;k<g_biasLowCount;k++)if(!g_biasLows[k].crossed&&c<g_biasLows[k].price)g_biasLows[k].crossed=true;}}
   for(int i=0;i<g_swingHighCount;i++){if(g_swingHighs[i].crossed)continue;if(c>g_swingHighs[i].price){g_swingHighs[i].crossed=true;g_swingTrend=1;for(int k=0;k<g_swingHighCount;k++)if(!g_swingHighs[k].crossed&&c>g_swingHighs[k].price)g_swingHighs[k].crossed=true;}}
   for(int i=0;i<g_swingLowCount;i++){if(g_swingLows[i].crossed)continue;if(c<g_swingLows[i].price){g_swingLows[i].crossed=true;g_swingTrend=-1;for(int k=0;k<g_swingLowCount;k++)if(!g_swingLows[k].crossed&&c<g_swingLows[k].price)g_swingLows[k].crossed=true;}}
   for(int i=0;i<g_internalHighCount;i++){if(g_internalHighs[i].crossed)continue;if(c>g_internalHighs[i].price){g_internalHighs[i].crossed=true;g_internalTrend=1;for(int k=0;k<g_internalHighCount;k++)if(!g_internalHighs[k].crossed&&c>g_internalHighs[k].price)g_internalHighs[k].crossed=true;}}
   for(int i=0;i<g_internalLowCount;i++){if(g_internalLows[i].crossed)continue;if(c<g_internalLows[i].price){g_internalLows[i].crossed=true;g_internalTrend=-1;for(int k=0;k<g_internalLowCount;k++)if(!g_internalLows[k].crossed&&c<g_internalLows[k].price)g_internalLows[k].crossed=true;}}
}

//+------------------------------------------------------------------+
void TriggerSoftReversal(int newDir)
{
   g_softReversalActive=true; g_softReversalDir=newDir;
   PrintFormat("*** SOFT REVERSAL *** dir=%d (swing still=%d) after %d counter-swing breaks",newDir,g_swingTrend,g_counterSwingCount);
   if(SoftReversal_InvalidateOBs)
   { int oldDir=-newDir;int inv=0;for(int i=g_iOB_count-1;i>=0;i--){if(g_iOB[i].bias==oldDir){for(int j=i;j<g_iOB_count-1;j++)g_iOB[j]=g_iOB[j+1];g_iOB_count--;inv++;}}if(inv>0)PrintFormat("SOFT REV: Flushed %d %s OBs",inv,oldDir==1?"bullish":"bearish"); }
}

void ResetSoftReversal(){g_softReversalActive=false;g_softReversalDir=0;g_counterSwingCount=0;}

//+------------------------------------------------------------------+
void OnTick()
{
   static datetime lastBar=0;datetime currentBar=iTime(_Symbol,PERIOD_M5,0);
   if(currentBar==lastBar){if(UseBreakeven)ManageBreakeven();return;}
   lastBar=currentBar;
   ResetDayIfNew();if(IsDailyLimitReached())return;if(!InSession())return;
   UpdateStructure();CheckEntry();ChartRedraw();
}

void ResetDay(){g_day.date=iTime(_Symbol,PERIOD_D1,0);g_day.tradesTotal=0;g_day.lossCount=0;g_day.tpHitToday=false;}
void ResetDayIfNew(){datetime today=iTime(_Symbol,PERIOD_D1,0);if(today!=g_day.date){ResetDay();SaveEAState();}}
bool IsDailyLimitReached(){if(g_day.tpHitToday)return true;if(g_day.lossCount>=MaxLossesPerDay)return true;if(g_day.tradesTotal>=MaxTradesPerDay)return true;return false;}
bool HasOpenPosition(){for(int i=PositionsTotal()-1;i>=0;i--){if(!posInfo.SelectByIndex(i))continue;if(posInfo.Magic()!=MagicNumber||posInfo.Symbol()!=_Symbol)continue;return true;}return false;}
bool SpreadOK(){if(!UseSpreadFilter)return true;double a=SymbolInfoDouble(_Symbol,SYMBOL_ASK),b=SymbolInfoDouble(_Symbol,SYMBOL_BID);if(a<=0||b<=0||g_pipValue<=0)return true;double s=(a-b)/g_pipValue;if(s>MaxSpreadPips){PrintFormat("Spread %.2f > %.2f",s,MaxSpreadPips);return false;}return true;}

bool InSession()
{
   datetime gmt=TimeGMT();if(gmt==0)gmt=TimeCurrent();MqlDateTime dt;TimeToStruct(gmt,dt);int h=dt.hour;
   bool inAsian=UseAsianSession&&HourInWindow(h,AsianStartGMT,AsianEndGMT);
   bool inLondon=UseLondonSession&&HourInWindow(h,LondonStartGMT,LondonEndGMT);
   bool inNY=UseNYSession&&HourInWindow(h,NYStartGMT,NYEndGMT);
   static datetime lA=0,lL=0,lN=0;datetime today=iTime(_Symbol,PERIOD_D1,0);
   if(LogSessionDebug)
   {
      if(inAsian&&today!=lA){datetime srv=TimeCurrent();MqlDateTime sd;TimeToStruct(srv,sd);int o=(int)((srv-gmt)/3600);PrintFormat("ASIAN OPEN GMT=%02d:%02d Server=%02d:%02d Offset=%+d bias=%d softRev=%s",dt.hour,dt.min,sd.hour,sd.min,o,g_biasTrend,g_softReversalActive?"ACTIVE":"no");lA=today;}
      if(inLondon&&today!=lL){datetime srv=TimeCurrent();MqlDateTime sd;TimeToStruct(srv,sd);int o=(int)((srv-gmt)/3600);PrintFormat("LONDON OPEN GMT=%02d:%02d Server=%02d:%02d Offset=%+d bias=%d swing=%d softRev=%s ctr=%d",dt.hour,dt.min,sd.hour,sd.min,o,g_biasTrend,g_swingTrend,g_softReversalActive?"ACTIVE":"no",g_counterSwingCount);lL=today;}
      if(inNY&&today!=lN){datetime srv=TimeCurrent();MqlDateTime sd;TimeToStruct(srv,sd);int o=(int)((srv-gmt)/3600);PrintFormat("NY OPEN GMT=%02d:%02d Server=%02d:%02d Offset=%+d bias=%d swing=%d softRev=%s ctr=%d",dt.hour,dt.min,sd.hour,sd.min,o,g_biasTrend,g_swingTrend,g_softReversalActive?"ACTIVE":"no",g_counterSwingCount);lN=today;}
   }
   return(inAsian||inLondon||inNY);
}

//+------------------------------------------------------------------+
void CleanAllObjects(){ObjectsDeleteAll(0,OBJ_PREFIX);}
string MakeObjName(string cat){g_objCounter++;return StringFormat("%s%s_%I64d",OBJ_PREFIX,cat,g_objCounter);}
void DrawPivotArrow(string c,datetime t,double p,int cd,color cl,int w,string tp){if(!ShowVisuals)return;string n=MakeObjName(c);if(!ObjectCreate(0,n,OBJ_ARROW,0,t,p))return;ObjectSetInteger(0,n,OBJPROP_ARROWCODE,cd);ObjectSetInteger(0,n,OBJPROP_COLOR,cl);ObjectSetInteger(0,n,OBJPROP_WIDTH,w);ObjectSetInteger(0,n,OBJPROP_BACK,false);ObjectSetInteger(0,n,OBJPROP_SELECTABLE,false);ObjectSetString(0,n,OBJPROP_TOOLTIP,tp);}
void DrawTextLabel(string c,datetime t,double p,string tx,color cl,int fs,int an){if(!ShowVisuals)return;string n=MakeObjName(c);if(!ObjectCreate(0,n,OBJ_TEXT,0,t,p))return;ObjectSetString(0,n,OBJPROP_TEXT,tx);ObjectSetInteger(0,n,OBJPROP_COLOR,cl);ObjectSetInteger(0,n,OBJPROP_FONTSIZE,fs);ObjectSetInteger(0,n,OBJPROP_ANCHOR,an);ObjectSetInteger(0,n,OBJPROP_SELECTABLE,false);ObjectSetInteger(0,n,OBJPROP_BACK,false);}
void DrawBOSLine(string c,datetime t1,datetime t2,double p,color cl,int w,ENUM_LINE_STYLE st,string lb){if(!ShowVisuals)return;string n=MakeObjName(c);if(!ObjectCreate(0,n,OBJ_TREND,0,t1,p,t2,p))return;ObjectSetInteger(0,n,OBJPROP_COLOR,cl);ObjectSetInteger(0,n,OBJPROP_WIDTH,w);ObjectSetInteger(0,n,OBJPROP_STYLE,st);ObjectSetInteger(0,n,OBJPROP_RAY_RIGHT,false);ObjectSetInteger(0,n,OBJPROP_RAY_LEFT,false);ObjectSetInteger(0,n,OBJPROP_SELECTABLE,false);ObjectSetInteger(0,n,OBJPROP_BACK,false);if(lb!=""){datetime m=(datetime)((long)t1+((long)t2-(long)t1)/2);DrawTextLabel(c+"_l",m,p,lb,cl,8,ANCHOR_LOWER);}}
void DrawOBBox(datetime t1,datetime t2,double pH,double pL,color cl,string lb){if(!ShowVisuals)return;string n=MakeObjName("OB");if(!ObjectCreate(0,n,OBJ_RECTANGLE,0,t1,pH,t2,pL))return;ObjectSetInteger(0,n,OBJPROP_COLOR,cl);ObjectSetInteger(0,n,OBJPROP_FILL,true);ObjectSetInteger(0,n,OBJPROP_BACK,true);ObjectSetInteger(0,n,OBJPROP_SELECTABLE,false);ObjectSetString(0,n,OBJPROP_TOOLTIP,lb);}
void DrawHLine(string c,datetime t1,datetime t2,double p,color cl,ENUM_LINE_STYLE st,string lb){if(!ShowVisuals)return;string n=MakeObjName(c);if(!ObjectCreate(0,n,OBJ_TREND,0,t1,p,t2,p))return;ObjectSetInteger(0,n,OBJPROP_COLOR,cl);ObjectSetInteger(0,n,OBJPROP_WIDTH,1);ObjectSetInteger(0,n,OBJPROP_STYLE,st);ObjectSetInteger(0,n,OBJPROP_RAY_RIGHT,false);ObjectSetInteger(0,n,OBJPROP_SELECTABLE,false);ObjectSetInteger(0,n,OBJPROP_BACK,false);if(lb!="")DrawTextLabel(c+"_l",t2,p,lb,cl,8,ANCHOR_LEFT);}

void RegisterOpenTrade(ulong tk,double ip){for(int i=0;i<MAX_TRACKED_TRADES;i++){if(!g_openTrades[i].inUse){g_openTrades[i].ticket=tk;g_openTrades[i].intendedTPProfit=ip;g_openTrades[i].inUse=true;return;}}}
double PopIntendedTPProfit(ulong tk){for(int i=0;i<MAX_TRACKED_TRADES;i++){if(g_openTrades[i].inUse&&g_openTrades[i].ticket==tk){double p=g_openTrades[i].intendedTPProfit;g_openTrades[i].ticket=0;g_openTrades[i].intendedTPProfit=0;g_openTrades[i].inUse=false;return p;}}return 0;}

int GetLeg(int sz){if(iBars(_Symbol,PERIOD_M5)<2*sz+1)return 0;double pH=iHigh(_Symbol,PERIOD_M5,sz),pL=iLow(_Symbol,PERIOD_M5,sz);bool isH=true,isL=true;for(int i=0;i<=2*sz;i++){if(i==sz)continue;if(iHigh(_Symbol,PERIOD_M5,i)>=pH)isH=false;if(iLow(_Symbol,PERIOD_M5,i)<=pL)isL=false;if(!isH&&!isL)return 0;}if(isH)return -1;if(isL)return 1;return 0;}
void UpdateStructure(){UpdatePivots(BiasLength,false,true);UpdatePivots(SwingLength,false,false);UpdatePivots(InternalLength,true,false);}
void PushPivot(SwingPoint &a[],int &c,const SwingPoint &p){if(c>0&&a[c-1].barTime==p.barTime)return;if(c<MAX_PIVOTS){a[c]=p;c++;}else{for(int j=0;j<MAX_PIVOTS-1;j++)a[j]=a[j+1];a[MAX_PIVOTS-1]=p;}}

void UpdatePivots(int sz,bool internal,bool isBias)
{
   int leg=GetLeg(sz);if(leg==0)return;SwingPoint p;p.price=(leg==1)?iLow(_Symbol,PERIOD_M5,sz):iHigh(_Symbol,PERIOD_M5,sz);p.barTime=iTime(_Symbol,PERIOD_M5,sz);p.barIndex=iBars(_Symbol,PERIOD_M5)-1-sz;p.crossed=false;
   if(isBias){if(leg==1)PushPivot(g_biasLows,g_biasLowCount,p);else PushPivot(g_biasHighs,g_biasHighCount,p);return;}
   if(leg==1){if(internal){PushPivot(g_internalLows,g_internalLowCount,p);g_lastInternalLowPrice=p.price;if(ShowInternalPivots){DrawPivotArrow("pil",p.barTime,p.price,241,InternalLowColor,1,StringFormat("int low %.5f",p.price));DrawTextLabel("pill",p.barTime,p.price," sl",InternalLowColor,7,ANCHOR_UPPER);}}else{PushPivot(g_swingLows,g_swingLowCount,p);if(ShowSwingPivots){DrawPivotArrow("psl",p.barTime,p.price,233,SwingLowColor,2,StringFormat("SWING low %.5f",p.price));DrawTextLabel("psll",p.barTime,p.price," SL",SwingLowColor,9,ANCHOR_UPPER);}}}
   else{if(internal){PushPivot(g_internalHighs,g_internalHighCount,p);g_lastInternalHighPrice=p.price;if(ShowInternalPivots){DrawPivotArrow("pih",p.barTime,p.price,242,InternalHighColor,1,StringFormat("int high %.5f",p.price));DrawTextLabel("pihl",p.barTime,p.price," sh",InternalHighColor,7,ANCHOR_LOWER);}}else{PushPivot(g_swingHighs,g_swingHighCount,p);if(ShowSwingPivots){DrawPivotArrow("psh",p.barTime,p.price,234,SwingHighColor,2,StringFormat("SWING high %.5f",p.price));DrawTextLabel("pshl",p.barTime,p.price," SH",SwingHighColor,9,ANCHOR_LOWER);}}}
}

double GetATR(){double b[1];if(CopyBuffer(g_atrHandle,0,1,1,b)<=0)return 0;return b[0];}

//+------------------------------------------------------------------+
int FindNearestOBForRetracement(int swingDir,double currentPrice)
{int bi=-1;double bd=DBL_MAX;for(int i=0;i<g_iOB_count;i++){if(!g_iOB[i].valid||!g_iOB[i].displaced)continue;if(swingDir==1&&g_iOB[i].bias==1&&g_iOB[i].obHigh<currentPrice){double d=currentPrice-g_iOB[i].obHigh;if(d<bd){bd=d;bi=i;}}if(swingDir==-1&&g_iOB[i].bias==-1&&g_iOB[i].obLow>currentPrice){double d=g_iOB[i].obLow-currentPrice;if(d<bd){bd=d;bi=i;}}}return bi;}

bool TryRetracementEntry(int swingDir,double closeNow,datetime tNow)
{
   if(!UseRetracementTrades||!SpreadOK()||IsDailyLimitReached()||HasOpenPosition())return false;
   double minRetraceDist=MinRetracementPips*g_pipValue,atr=GetATR();if(atr<=0)return false;double slDist=atr*RetraceSL_ATR_Mult;
   if(swingDir==1){if(g_lastInternalHighPrice<=0)return false;double rd=g_lastInternalHighPrice-closeNow;if(rd<minRetraceDist){PrintFormat("Retrace SELL skip — %.1f pip < %d",rd/g_pipValue,MinRetracementPips);return false;}double bid=SymbolInfoDouble(_Symbol,SYMBOL_BID);int oi=FindNearestOBForRetracement(1,bid);if(oi<0){PrintFormat("Retrace SELL skip — no OB below");return false;}double tp=NormalizeDouble(g_iOB[oi].obHigh,_Digits),sl=NormalizeDouble(bid+slDist,_Digits),td=bid-tp;if(td<=0)return false;double rr=td/slDist;if(rr<RetraceRR_Minimum){PrintFormat("Retrace SELL skip — RR %.2f < %.1f",rr,RetraceRR_Minimum);return false;}PrintFormat("Retrace SELL: retrace=%.1f pip entry=%.5f SL=%.5f TP=%.5f RR=1:%.1f",rd/g_pipValue,bid,sl,tp,rr);return OpenRetraceTrade(ORDER_TYPE_SELL,bid,sl,tp,slDist,td,tNow);}
   else if(swingDir==-1){if(g_lastInternalLowPrice<=0)return false;double rd=closeNow-g_lastInternalLowPrice;if(rd<minRetraceDist){PrintFormat("Retrace BUY skip — %.1f pip < %d",rd/g_pipValue,MinRetracementPips);return false;}double ask=SymbolInfoDouble(_Symbol,SYMBOL_ASK);int oi=FindNearestOBForRetracement(-1,ask);if(oi<0){PrintFormat("Retrace BUY skip — no OB above");return false;}double tp=NormalizeDouble(g_iOB[oi].obLow,_Digits),sl=NormalizeDouble(ask-slDist,_Digits),td=tp-ask;if(td<=0)return false;double rr=td/slDist;if(rr<RetraceRR_Minimum){PrintFormat("Retrace BUY skip — RR %.2f < %.1f",rr,RetraceRR_Minimum);return false;}PrintFormat("Retrace BUY: retrace=%.1f pip entry=%.5f SL=%.5f TP=%.5f RR=1:%.1f",rd/g_pipValue,ask,sl,tp,rr);return OpenRetraceTrade(ORDER_TYPE_BUY,ask,sl,tp,slDist,td,tNow);}
   return false;
}

bool OpenRetraceTrade(ENUM_ORDER_TYPE type,double ep,double sl,double tp,double slDist,double tpDist,datetime tNow)
{
   double lots=CalculateLotSize(slDist);if(lots<=0){Print("Retrace lot fail");return false;}
   double tv=SymbolInfoDouble(_Symbol,SYMBOL_TRADE_TICK_VALUE),ts=SymbolInfoDouble(_Symbol,SYMBOL_TRADE_TICK_SIZE);double itp=0;if(ts>0)itp=(tpDist/ts)*tv*lots;
   bool res=(type==ORDER_TYPE_BUY)?trade.Buy(lots,_Symbol,ep,sl,tp,"SMC_RET"):trade.Sell(lots,_Symbol,ep,sl,tp,"SMC_RET");
   if(res){g_day.tradesTotal++;ulong tk=trade.ResultOrder();RegisterOpenTrade(tk,itp);SaveEAState();PrintFormat("RETRACE: %s lots=%.2f SL=%.5f TP=%.5f tk=%I64u daily=%d/%d",EnumToString(type),lots,sl,tp,tk,g_day.tradesTotal,MaxTradesPerDay);
   if(ShowTradeMarkers){datetime tE=tNow+PeriodSeconds(PERIOD_M5)*40;int ac=(type==ORDER_TYPE_BUY)?233:234;string lb=(type==ORDER_TYPE_BUY)?"RET BUY":"RET SELL";DrawPivotArrow("re",tNow,ep,ac,RetraceEntryColor,2,lb);DrawTextLabel("rel",tNow,ep," "+lb,RetraceEntryColor,9,type==ORDER_TYPE_BUY?ANCHOR_UPPER:ANCHOR_LOWER);DrawHLine("rsl",tNow,tE,sl,SLColor,STYLE_DOT,"SL");DrawHLine("rtp",tNow,tE,tp,TPColor,STYLE_DOT,"TP");}}
   else PrintFormat("Retrace fail: %u %s",trade.ResultRetcode(),trade.ResultRetcodeDescription());return res;
}

//+------------------------------------------------------------------+
void CheckEntry()
{
   double closeNow=iClose(_Symbol,PERIOD_M5,1);datetime tNow=iTime(_Symbol,PERIOD_M5,1);

   // ── Bias (unchanged) ──
   for(int i=0;i<g_biasHighCount;i++){if(g_biasHighs[i].crossed||g_biasHighs[i].price<=0)continue;if(closeNow>g_biasHighs[i].price){string t=(g_biasTrend==-1)?"CHoCH":"BOS";g_biasHighs[i].crossed=true;g_biasTrend=1;PrintFormat("BIAS Bull %s @ %.5f",t,g_biasHighs[i].price);for(int k=0;k<g_biasHighCount;k++)if(!g_biasHighs[k].crossed&&closeNow>g_biasHighs[k].price)g_biasHighs[k].crossed=true;break;}}
   for(int i=0;i<g_biasLowCount;i++){if(g_biasLows[i].crossed||g_biasLows[i].price<=0)continue;if(closeNow<g_biasLows[i].price){string t=(g_biasTrend==1)?"CHoCH":"BOS";g_biasLows[i].crossed=true;g_biasTrend=-1;PrintFormat("BIAS Bear %s @ %.5f",t,g_biasLows[i].price);for(int k=0;k<g_biasLowCount;k++)if(!g_biasLows[k].crossed&&closeNow<g_biasLows[k].price)g_biasLows[k].crossed=true;break;}}

   // ── Swing (with soft reversal lifecycle) ──
   for(int i=0;i<g_swingHighCount;i++){if(g_swingHighs[i].crossed||g_swingHighs[i].price<=0)continue;if(closeNow>g_swingHighs[i].price){string t=(g_swingTrend==-1)?"CHoCH":"BOS";g_swingHighs[i].crossed=true;g_swingTrend=1;
   if(UseSoftReversal){if(g_softReversalDir==1){PrintFormat("Swing BULL confirmed — soft rev graduated");ResetSoftReversal();}else if(g_softReversalDir==-1){PrintFormat("Swing BULL — bearish soft rev cancelled");ResetSoftReversal();}}
   PrintFormat("Swing Bull %s @ %.5f → swing=BULLISH (bias=%d)",t,g_swingHighs[i].price,g_biasTrend);if(ShowBOSLines)DrawBOSLine("bs",g_swingHighs[i].barTime,tNow,g_swingHighs[i].price,SwingBOSColor,2,STYLE_SOLID,"Swing "+t);for(int k=0;k<g_swingHighCount;k++)if(!g_swingHighs[k].crossed&&closeNow>g_swingHighs[k].price)g_swingHighs[k].crossed=true;break;}}

   for(int i=0;i<g_swingLowCount;i++){if(g_swingLows[i].crossed||g_swingLows[i].price<=0)continue;if(closeNow<g_swingLows[i].price){string t=(g_swingTrend==1)?"CHoCH":"BOS";g_swingLows[i].crossed=true;g_swingTrend=-1;
   if(UseSoftReversal){if(g_softReversalDir==-1){PrintFormat("Swing BEAR confirmed — soft rev graduated");ResetSoftReversal();}else if(g_softReversalDir==1){PrintFormat("Swing BEAR — bullish soft rev cancelled");ResetSoftReversal();}}
   PrintFormat("Swing Bear %s @ %.5f → swing=BEARISH (bias=%d)",t,g_swingLows[i].price,g_biasTrend);if(ShowBOSLines)DrawBOSLine("bs",g_swingLows[i].barTime,tNow,g_swingLows[i].price,SwingBOSColor,2,STYLE_SOLID,"Swing "+t);for(int k=0;k<g_swingLowCount;k++)if(!g_swingLows[k].crossed&&closeNow<g_swingLows[k].price)g_swingLows[k].crossed=true;break;}}

   // ── Internal (with soft reversal counter + entry) ──
   bool biasAllowsBull=(!UseBiasFilter||g_biasTrend==1);
   bool biasAllowsBear=(!UseBiasFilter||g_biasTrend==-1);

   int effectiveSwing=g_swingTrend;
   if(UseSoftReversal&&g_softReversalActive) effectiveSwing=g_softReversalDir;

   for(int i=0;i<g_internalHighCount;i++)
   {
      if(g_internalHighs[i].crossed||g_internalHighs[i].price<=0)continue;
      if(closeNow>g_internalHighs[i].price)
      {
         string tag=(g_internalTrend==-1)?"CHoCH":"BOS";
         g_internalHighs[i].crossed=true;g_internalTrend=1;

         // Counter-swing tracking
         if(UseSoftReversal&&g_swingTrend==-1&&!g_softReversalActive)
         { g_counterSwingCount++; PrintFormat("Counter-swing bull %s #%d @ %.5f (need %d)",tag,g_counterSwingCount,g_internalHighs[i].price,SoftReversalCount); if(g_counterSwingCount>=SoftReversalCount)TriggerSoftReversal(1); }
         if(UseSoftReversal&&g_swingTrend==1&&!g_softReversalActive)g_counterSwingCount=0;

         // Entry: use effectiveSwing, bypass bias filter during soft reversal
         bool biasOK = g_softReversalActive ? true : biasAllowsBull;

         if(effectiveSwing==1 && biasOK)
         {
            PrintFormat("Internal Bull %s @ %.5f [CONFIRMED — effSw=1 bias=%d%s]",tag,g_internalHighs[i].price,g_biasTrend,g_softReversalActive?" SOFT_REV":"");
            StoreOB(g_internalHighs[i].barIndex,true,1,g_softReversalActive);
            if(ShowBOSLines)DrawBOSLine("bi",g_internalHighs[i].barTime,tNow,g_internalHighs[i].price,InternalBOSColor,1,STYLE_DASH,"int "+tag);
         }
         else if(effectiveSwing==-1&&UseRetracementTrades)
         { PrintFormat("Internal Bull %s @ %.5f [RETRACE candidate — swing=-1]",tag,g_internalHighs[i].price); TryRetracementEntry(-1,closeNow,tNow); }
         else
            PrintFormat("Internal Bull %s @ %.5f [SKIPPED — sw=%d effSw=%d bi=%d]",tag,g_internalHighs[i].price,g_swingTrend,effectiveSwing,g_biasTrend);

         for(int k=0;k<g_internalHighCount;k++)if(!g_internalHighs[k].crossed&&closeNow>g_internalHighs[k].price)g_internalHighs[k].crossed=true;break;
      }
   }

   for(int i=0;i<g_internalLowCount;i++)
   {
      if(g_internalLows[i].crossed||g_internalLows[i].price<=0)continue;
      if(closeNow<g_internalLows[i].price)
      {
         string tag=(g_internalTrend==1)?"CHoCH":"BOS";
         g_internalLows[i].crossed=true;g_internalTrend=-1;

         // Counter-swing tracking
         if(UseSoftReversal&&g_swingTrend==1&&!g_softReversalActive)
         { g_counterSwingCount++; PrintFormat("Counter-swing bear %s #%d @ %.5f (need %d)",tag,g_counterSwingCount,g_internalLows[i].price,SoftReversalCount); if(g_counterSwingCount>=SoftReversalCount)TriggerSoftReversal(-1); }
         if(UseSoftReversal&&g_swingTrend==-1&&!g_softReversalActive)g_counterSwingCount=0;

         // Entry: use effectiveSwing, bypass bias filter during soft reversal
         bool biasOK = g_softReversalActive ? true : biasAllowsBear;

         if(effectiveSwing==-1 && biasOK)
         {
            PrintFormat("Internal Bear %s @ %.5f [CONFIRMED — effSw=-1 bias=%d%s]",tag,g_internalLows[i].price,g_biasTrend,g_softReversalActive?" SOFT_REV":"");
            StoreOB(g_internalLows[i].barIndex,true,-1,g_softReversalActive);
            if(ShowBOSLines)DrawBOSLine("bi",g_internalLows[i].barTime,tNow,g_internalLows[i].price,InternalBOSColor,1,STYLE_DASH,"int "+tag);
         }
         else if(effectiveSwing==1&&UseRetracementTrades)
         { PrintFormat("Internal Bear %s @ %.5f [RETRACE candidate — swing=1]",tag,g_internalLows[i].price); TryRetracementEntry(1,closeNow,tNow); }
         else
            PrintFormat("Internal Bear %s @ %.5f [SKIPPED — sw=%d effSw=%d bi=%d]",tag,g_internalLows[i].price,g_swingTrend,effectiveSwing,g_biasTrend);

         for(int k=0;k<g_internalLowCount;k++)if(!g_internalLows[k].crossed&&closeNow<g_internalLows[k].price)g_internalLows[k].crossed=true;break;
      }
   }

   CleanOBs(true);
   UpdateDisplacement();
   if(!IsDailyLimitReached()&&!HasOpenPosition()) LookForOBEntry();
}

//+------------------------------------------------------------------+
void StoreOB(int pivotBarIndex,bool internal,int bias,bool isSoftRevOB=false)
{
   int totalBars=iBars(_Symbol,PERIOD_M5);int fromBar=totalBars-1-pivotBarIndex;
   if(fromBar<1)fromBar=1;if(fromBar>OB_Lookback)fromBar=OB_Lookback;
   double atr=GetATR();int bestBar=1;double bestVal=0;
   for(int i=1;i<=fromBar;i++){double h=iHigh(_Symbol,PERIOD_M5,i),l=iLow(_Symbol,PERIOD_M5,i),rng=h-l;bool hv=UseATRFilter&&(atr>0)&&(rng>=2*atr);double pH=hv?l:h,pL=hv?h:l;if(bias==-1){if(pH>bestVal){bestVal=pH;bestBar=i;}}else{if(bestVal==0||pL<bestVal){bestVal=pL;bestBar=i;}}}

   OrderBlock ob;ob.obHigh=iHigh(_Symbol,PERIOD_M5,bestBar);ob.obLow=iLow(_Symbol,PERIOD_M5,bestBar);ob.obTime=iTime(_Symbol,PERIOD_M5,bestBar);ob.bias=bias;ob.valid=true;ob.displaced=false;ob.isSoftRevOB=isSoftRevOB;

   if(UseOBSizeFilter){double sz=(ob.obHigh-ob.obLow)/g_pipValue;if(sz<MinOBSizePips||sz>MaxOBSizePips){PrintFormat("OB rejected: %.1f pips",sz);return;}}

   if(internal)
   {
      if(g_iOB_count<MAX_OB){g_iOB[g_iOB_count]=ob;g_iOB_count++;}else{for(int j=0;j<MAX_OB-1;j++)g_iOB[j]=g_iOB[j+1];g_iOB[MAX_OB-1]=ob;}
      if(ShowOBBoxes){datetime tEnd=ob.obTime+PeriodSeconds(PERIOD_M5)*30;DrawOBBox(ob.obTime,tEnd,ob.obHigh,ob.obLow,(bias==1)?BullOBColor:BearOBColor,StringFormat("%s OB %.5f-%.5f (%.1f pip)%s",bias==1?"Bull":"Bear",ob.obLow,ob.obHigh,(ob.obHigh-ob.obLow)/g_pipValue,isSoftRevOB?" [SR]":""));}
   }
   else{if(g_sOB_count<MAX_OB){g_sOB[g_sOB_count]=ob;g_sOB_count++;}else{for(int j=0;j<MAX_OB-1;j++)g_sOB[j]=g_sOB[j+1];g_sOB[MAX_OB-1]=ob;}}
}

void UpdateDisplacement()
{
   double closeNow=iClose(_Symbol,PERIOD_M5,1);
   double normalDist=OB_MinDisplacementPips*g_pipValue;
   double softRevDist=(SoftRev_DisplacementPips>0)?(SoftRev_DisplacementPips*g_pipValue):normalDist;

   for(int i=0;i<g_iOB_count;i++)
   {
      if(g_iOB[i].displaced)continue;
      double minDist = (UseSoftReversal && g_iOB[i].isSoftRevOB) ? softRevDist : normalDist;

      if(g_iOB[i].bias==1&&closeNow>g_iOB[i].obHigh+minDist){g_iOB[i].displaced=true;PrintFormat("OB displaced (bullish) zone=%.5f-%.5f close=%.5f%s",g_iOB[i].obLow,g_iOB[i].obHigh,closeNow,g_iOB[i].isSoftRevOB?" [SR disp]":"");}
      if(g_iOB[i].bias==-1&&closeNow<g_iOB[i].obLow-minDist){g_iOB[i].displaced=true;PrintFormat("OB displaced (bearish) zone=%.5f-%.5f close=%.5f%s",g_iOB[i].obLow,g_iOB[i].obHigh,closeNow,g_iOB[i].isSoftRevOB?" [SR disp]":"");}
   }
}

void CleanOBs(bool internal)
{
   double closeNow=iClose(_Symbol,PERIOD_M5,1),highNow=iHigh(_Symbol,PERIOD_M5,1),lowNow=iLow(_Symbol,PERIOD_M5,1);
   double mitigH=OB_UseCloseMitigation?closeNow:highNow,mitigL=OB_UseCloseMitigation?closeNow:lowNow;
   if(internal){for(int i=g_iOB_count-1;i>=0;i--){bool mit=false;if(g_iOB[i].bias==-1&&mitigH>g_iOB[i].obHigh)mit=true;if(g_iOB[i].bias==1&&mitigL<g_iOB[i].obLow)mit=true;if(mit){for(int j=i;j<g_iOB_count-1;j++)g_iOB[j]=g_iOB[j+1];g_iOB_count--;}}}
   else{for(int i=g_sOB_count-1;i>=0;i--){bool mit=false;if(g_sOB[i].bias==-1&&mitigH>g_sOB[i].obHigh)mit=true;if(g_sOB[i].bias==1&&mitigL<g_sOB[i].obLow)mit=true;if(mit){for(int j=i;j<g_sOB_count-1;j++)g_sOB[j]=g_sOB[j+1];g_sOB_count--;}}}
}

//+------------------------------------------------------------------+
//| ULTIMATE regime/reversal scoring                                |
//+------------------------------------------------------------------+
int MinutesFromSessionOpen()
{
   datetime gmt=TimeGMT(); if(gmt==0) gmt=TimeCurrent();
   MqlDateTime dt; TimeToStruct(gmt,dt);
   int h=dt.hour, m=dt.min;

   if(UseLondonSession && HourInWindow(h,LondonStartGMT,LondonEndGMT))
   {
      int mins=(h-LondonStartGMT)*60+m;
      if(mins<0) mins+=24*60;
      return mins;
   }
   if(UseNYSession && HourInWindow(h,NYStartGMT,NYEndGMT))
   {
      int mins=(h-NYStartGMT)*60+m;
      if(mins<0) mins+=24*60;
      return mins;
   }
   if(UseAsianSession && HourInWindow(h,AsianStartGMT,AsianEndGMT))
   {
      int mins=(h-AsianStartGMT)*60+m;
      if(mins<0) mins+=24*60;
      return mins;
   }
   return -1;
}

int CurrentMainSession()
{
   datetime gmt=TimeGMT(); if(gmt==0) gmt=TimeCurrent();
   MqlDateTime dt; TimeToStruct(gmt,dt);
   int h=dt.hour;
   if(UseLondonSession && HourInWindow(h,LondonStartGMT,LondonEndGMT)) return 2;
   if(UseNYSession && HourInWindow(h,NYStartGMT,NYEndGMT)) return 3;
   if(UseAsianSession && HourInWindow(h,AsianStartGMT,AsianEndGMT)) return 1;
   return 0;
}

bool HasDisplacedOBInDir(int dir,bool softOnly)
{
   for(int i=0;i<g_iOB_count;i++)
   {
      if(!g_iOB[i].valid || !g_iOB[i].displaced) continue;
      if(g_iOB[i].bias!=dir) continue;
      if(softOnly && !g_iOB[i].isSoftRevOB) continue;
      return true;
   }
   return false;
}

double RecentRangePips(int bars)
{
   int total=iBars(_Symbol,PERIOD_M5);
   if(total<bars+2) return 0.0;
   double hi=iHigh(_Symbol,PERIOD_M5,1), lo=iLow(_Symbol,PERIOD_M5,1);
   for(int i=1;i<=bars;i++)
   {
      double h=iHigh(_Symbol,PERIOD_M5,i), l=iLow(_Symbol,PERIOD_M5,i);
      if(h>hi) hi=h;
      if(l<lo) lo=l;
   }
   if(g_pipValue<=0.0) return 0.0;
   return (hi-lo)/g_pipValue;
}

int UltimateReversalScore(int dir)
{
   int score=0;

   if(g_softReversalActive && g_softReversalDir==dir) score++;
   if(g_counterSwingCount>=SoftReversalCount) score++;

   int sess=CurrentMainSession();
   if(sess==2 || sess==3) score++;

   int mins=MinutesFromSessionOpen();
   if(mins>=Ultimate_MinSessionMinutes && mins<=Ultimate_MaxSessionMinutes) score++;

   if(HasDisplacedOBInDir(dir,true)) score++;

   double rr=RecentRangePips(12);
   if(rr>=MinRetracementPips) score++;

   if(SpreadOK()) score++;

   return score;
}

bool UltimateAllowOBEntry(const OrderBlock &ob,int dir)
{
   if(!UseUltimateRegimeEngine) return true;

   if(Ultimate_OnlyScoreSoftRevOBs && !ob.isSoftRevOB) return true;

   if(ob.isSoftRevOB)
   {
      if(!g_softReversalActive || g_softReversalDir!=dir)
      {
         if(Ultimate_LogDebug) PrintFormat("ULTIMATE skip %s - SR OB but soft reversal not active/aligned",dir==1?"BUY":"SELL");
         return false;
      }
      if(Ultimate_RequireFreshDisplacement && !ob.displaced)
      {
         if(Ultimate_LogDebug) PrintFormat("ULTIMATE skip %s - SR OB not displaced",dir==1?"BUY":"SELL");
         return false;
      }
   }

   int score=UltimateReversalScore(dir);
   if(score<Ultimate_MinReversalScore)
   {
      if(Ultimate_LogDebug)
         PrintFormat("ULTIMATE skip %s - reversal score %d < %d",dir==1?"BUY":"SELL",score,Ultimate_MinReversalScore);
      return false;
   }

   if(Ultimate_LogDebug)
      PrintFormat("ULTIMATE allow %s - reversal score %d/%d",dir==1?"BUY":"SELL",score,Ultimate_MinReversalScore);
   return true;
}

//+------------------------------------------------------------------+
void LookForOBEntry(){if(!SpreadOK())return;double ask=SymbolInfoDouble(_Symbol,SYMBOL_ASK),bid=SymbolInfoDouble(_Symbol,SYMBOL_BID);ScanOBs(ask,bid);}

bool ScanOBs(double ask,double bid)
{
   int effectiveSwing=g_swingTrend;
   if(UseSoftReversal&&g_softReversalActive)effectiveSwing=g_softReversalDir;

   for(int i=0;i<g_iOB_count;i++)
   {
      if(!g_iOB[i].valid||!g_iOB[i].displaced)continue;
      int bias=g_iOB[i].bias;double obH=g_iOB[i].obHigh,obL=g_iOB[i].obLow;
      if(bias==1&&effectiveSwing==1&&ask>=obL&&ask<=obH)
      {
         if(!UltimateAllowOBEntry(g_iOB[i],1)) continue;
         if(OpenTrade(ORDER_TYPE_BUY,ask,obH,obL)){g_iOB[i].valid=false;return true;}
      }
      if(bias==-1&&effectiveSwing==-1&&bid>=obL&&bid<=obH)
      {
         if(!UltimateAllowOBEntry(g_iOB[i],-1)) continue;
         if(OpenTrade(ORDER_TYPE_SELL,bid,obH,obL)){g_iOB[i].valid=false;return true;}
      }
   }
   return false;
}

//+------------------------------------------------------------------+
bool OpenTrade(ENUM_ORDER_TYPE type,double ep,double obH,double obL)
{
   double sl,tp,slDist;
   if(UseDynamicSLTP){double bf=OB_SL_BufferPips*g_pipValue;if(type==ORDER_TYPE_BUY){sl=NormalizeDouble(obL-bf,_Digits);slDist=ep-sl;tp=NormalizeDouble(ep+slDist*DynamicRR_Ratio,_Digits);}else{sl=NormalizeDouble(obH+bf,_Digits);slDist=sl-ep;tp=NormalizeDouble(ep-slDist*DynamicRR_Ratio,_Digits);}if(slDist<=0)return false;PrintFormat("Dynamic: entry=%.5f SL=%.5f(%.1f) TP=%.5f(%.1f) RR=1:%.1f",ep,sl,slDist/g_pipValue,tp,MathAbs(tp-ep)/g_pipValue,DynamicRR_Ratio);}
   else{slDist=SL_Pips*g_pipValue;double tpd=TP_Pips*g_pipValue;sl=(type==ORDER_TYPE_BUY)?NormalizeDouble(ep-slDist,_Digits):NormalizeDouble(ep+slDist,_Digits);tp=(type==ORDER_TYPE_BUY)?NormalizeDouble(ep+tpd,_Digits):NormalizeDouble(ep-tpd,_Digits);}

   double lots=CalculateLotSize(slDist);if(lots<=0)return false;
   double tpd2=MathAbs(tp-ep),tv=SymbolInfoDouble(_Symbol,SYMBOL_TRADE_TICK_VALUE),ts=SymbolInfoDouble(_Symbol,SYMBOL_TRADE_TICK_SIZE);double itp=0;if(ts>0)itp=(tpd2/ts)*tv*lots;

   bool res=(type==ORDER_TYPE_BUY)?trade.Buy(lots,_Symbol,ep,sl,tp,"SMC_EA"):trade.Sell(lots,_Symbol,ep,sl,tp,"SMC_EA");
   if(res)
   {
      g_day.tradesTotal++;ulong tk=trade.ResultOrder();RegisterOpenTrade(tk,itp);SaveEAState();
      PrintFormat("Trade: %s lots=%.2f SL=%.5f TP=%.5f tk=%I64u daily=%d/%d bias=%d sw=%d effSw=%d softRev=%s",
                  EnumToString(type),lots,sl,tp,tk,g_day.tradesTotal,MaxTradesPerDay,g_biasTrend,g_swingTrend,
                  (UseSoftReversal&&g_softReversalActive)?g_softReversalDir:g_swingTrend,g_softReversalActive?"ACTIVE":"no");
      if(ShowTradeMarkers)
      {datetime tN=iTime(_Symbol,PERIOD_M5,0);datetime tE=tN+PeriodSeconds(PERIOD_M5)*40;int ac=(type==ORDER_TYPE_BUY)?233:234;string lb=(type==ORDER_TYPE_BUY)?"BUY":"SELL";if(g_softReversalActive)lb="SR "+lb;
       DrawPivotArrow("en",tN,ep,ac,EntryColor,2,StringFormat("%s %.5f",lb,ep));DrawTextLabel("enl",tN,ep," "+lb,EntryColor,9,type==ORDER_TYPE_BUY?ANCHOR_UPPER:ANCHOR_LOWER);DrawHLine("esl",tN,tE,sl,SLColor,STYLE_DOT,StringFormat("SL %.5f",sl));DrawHLine("etp",tN,tE,tp,TPColor,STYLE_DOT,StringFormat("TP %.5f",tp));}
   }
   else PrintFormat("Trade fail: %u %s",trade.ResultRetcode(),trade.ResultRetcodeDescription());
   return res;
}

double CalculateLotSize(double slDist){double bal=AccountInfoDouble(ACCOUNT_BALANCE),rm=bal*RiskPercent/100.0;double tv=SymbolInfoDouble(_Symbol,SYMBOL_TRADE_TICK_VALUE),ts=SymbolInfoDouble(_Symbol,SYMBOL_TRADE_TICK_SIZE);if(ts==0||tv==0)return 0;double vpl=(slDist/ts)*tv;if(vpl==0)return 0;double l=MathFloor((rm/vpl)/SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_STEP))*SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_STEP);l=MathMax(l,SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_MIN));l=MathMin(l,SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_MAX));return NormalizeDouble(l,2);}

void ManageBreakeven(){if(!UseBreakeven)return;double bd=BE_Pips*g_pipValue;for(int i=PositionsTotal()-1;i>=0;i--){if(!posInfo.SelectByIndex(i))continue;if(posInfo.Magic()!=MagicNumber||posInfo.Symbol()!=_Symbol)continue;ulong tk=posInfo.Ticket();double op=posInfo.PriceOpen(),cs=posInfo.StopLoss(),ct=posInfo.TakeProfit();if(posInfo.PositionType()==POSITION_TYPE_BUY){double b=SymbolInfoDouble(_Symbol,SYMBOL_BID);double ns=NormalizeDouble(op+g_pipValue,_Digits);if(b>=op+bd&&cs<ns){trade.PositionModify(tk,ns,ct);PrintFormat("BE BUY tk=%I64u SL=%.5f",tk,ns);}}else{double a=SymbolInfoDouble(_Symbol,SYMBOL_ASK);double ns=NormalizeDouble(op-g_pipValue,_Digits);if(a<=op-bd&&(cs>ns||cs==0)){trade.PositionModify(tk,ns,ct);PrintFormat("BE SELL tk=%I64u SL=%.5f",tk,ns);}}}}

void OnTradeTransaction(const MqlTradeTransaction &trans,const MqlTradeRequest &request,const MqlTradeResult &result)
{
   if(trans.type!=TRADE_TRANSACTION_DEAL_ADD)return;ulong dk=trans.deal;if(dk==0)return;if(!HistoryDealSelect(dk))return;
   long magic=HistoryDealGetInteger(dk,DEAL_MAGIC);if(magic!=MagicNumber)return;
   ENUM_DEAL_ENTRY entry=(ENUM_DEAL_ENTRY)HistoryDealGetInteger(dk,DEAL_ENTRY);if(entry!=DEAL_ENTRY_OUT&&entry!=DEAL_ENTRY_OUT_BY)return;
   double profit=HistoryDealGetDouble(dk,DEAL_PROFIT);ulong posID=(ulong)HistoryDealGetInteger(dk,DEAL_POSITION_ID);double itp=PopIntendedTPProfit(posID);
   if(profit<0){g_day.lossCount++;SaveEAState();PrintFormat("Loss: %.2f losses=%d/%d",profit,g_day.lossCount,MaxLossesPerDay);return;}
   double th=itp*(TPHitThreshold/100.0);
   if(itp>0&&profit>=th){g_day.tpHitToday=true;SaveEAState();PrintFormat("TP hit: %.2f — done today",profit);}
   else{SaveEAState();PrintFormat("BE/scratch: %.2f — continue",profit);}
}
//+------------------------------------------------------------------+
