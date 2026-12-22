// For n = 3*eps mod 9 every coordinate is eps mod 3.
// (eps+3t)^3 = eps+9t mod 27, hence n and s determine z mod 9.
// Since 3 does not divide d, only one of nine consecutive steps can work.
// The 81/243 mask checks every lift of that residue. The character test
// applies only to cube-free targets. All exact checks remain in force.
int packed9(U d,const Roots& roots,U low,I sign,bs9::Target& target){
 auto& masks=packed_target<9>(n);
 const int neg=sign>0;
 const U rem=low%d;
 for(U root:roots){
  U r=neg&&root?d-root:root;
  U u=low+(r>=rem?r-rem:r+d-rem);
  if(u>zmax)continue;
  int i=masks.skip[neg][d%81][u%9];
  if(i<0||UW(u)+UW(i)*d>zmax)continue;
  u+=i*d;
  for(;;){
   U count=(zmax-u)/576>=d?576:(zmax-u)/d;
   U live=count>=567?~U(0):~U(0)>>(63-count/9);
   U b=masks.word(neg,d,u,live);
   while(b){
    U j=__builtin_ctzll(b);
    U v=u+9*j*d;
    I z=neg?-I(v):I(v);
    ++positions;
    if((!target.specialized||target.admissible(sign*I(d),z))&&exact(d,z))return 1;
    b&=b-1;
   }
   if(count<576)break;
   u+=576*d;
   if((++ticks&4095)==0&&cancelled())return 2;
  }
 }
 return 0;
}
