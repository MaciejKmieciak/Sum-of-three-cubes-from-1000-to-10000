// Canonical signs imply z has sign opposite s and residue eps mod 3.
// For |z| > cr there is only one possible residue class in three steps.
int packed9(U d,const Roots& roots,U low,I sign,bs9::Target& target){
 auto& masks=pair_target(n);
 const int neg=sign>0;
 const U rem=low%d;
 for(U root:roots){
  U r=neg&&root?d-root:root;
  U u=low+(r>=rem?r-rem:r+d-rem);
  if(u>zmax)continue;
  int i=masks.skip[neg][d%81][u%3];
  if(i<0||UW(u)+UW(i)*d>zmax)continue;
  u+=i*d;
  for(;;){
   U count=(zmax-u)/192>=d?192:(zmax-u)/d;
   U live=count>=189?~U(0):~U(0)>>(63-count/3);
   U b=masks.word(neg,d,u,live);
   while(b){
    U j=__builtin_ctzll(b);
    U v=u+3*j*d;
    I z=neg?-I(v):I(v);
    ++positions;
    if(target.admissible(sign*I(d),z)&&exact(d,z))return 1;
    b&=b-1;
   }
   if(count<192)break;
   u+=192*d;
   if((++ticks&4095)==0&&cancelled())return 2;
  }
 }
 return 0;
}
