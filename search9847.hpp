// Canonical wedge for |z|>21. Handle the entire exceptional interval separately.
int screen9847(U d,const Roots& roots){
 if(zmin<=21 && d<=19108){
  for(I z=-I(std::min(zmax,U(21)));z<=I(std::min(zmax,U(21)));++z)
   if(U(std::abs(z))>=zmin && exact(d,z))return 1;
 }
 // |9847-z^3| <= 19108 for |z|<=21, and d divides this nonzero integer.
 // For 3 not dividing d, z = n-s mod 3 fixes the shift. Reuse
 // stride-three masks. Keep the original progression for powers of 3.
 if(d%3)return pair_large(d,roots);
 U low=std::max({U(22),zmin,canonical_lower(d)});
 if(low>zmax)return 0;
 U rem=low%d;
 for(U root:roots)for(int neg=0;neg<2;neg++){
  U r=neg&&root?d-root:root;
  U u=low+(r>=rem?r-rem:r+d-rem);
  if(u>zmax)continue;
  // Only test live bits. A full word cannot overflow the interval.
  for(;;){
   U live=(zmax-u)/64>=d ? ~U(0) : (~U(0)>>(63-(zmax-u)/d));
   U b=live&sieve9847<32>.get(neg,d,u)&sieve9847<27,81>.get(neg,d,u)&sieve9847<7>.get(neg,d,u);
   if(b)b&=sieve9847<13>.get(neg,d,u)&sieve9847<19>.get(neg,d,u)&sieve9847<31>.get(neg,d,u);
   if(b)b&=sieve9847<37>.get(neg,d,u)&sieve9847<43>.get(neg,d,u)&sieve9847<11>.get(neg,d,u);
   if(b)b&=sieve9847<17>.get(neg,d,u)&sieve9847<23>.get(neg,d,u)&sieve9847<29>.get(neg,d,u);
   while(b){
    U i=__builtin_ctzll(b);
    UW v=UW(u)+UW(i)*d;
    if(v>zmax)break;
    ++positions;
    if(exact(d,neg?-I(v):I(v)))return 1;
    b&=b-1;
   }
   if((zmax-u)/64<d)break;
   u+=64*d;
   if((++ticks&4095)==0&&cancelled())return 2;
  }
 }
 return 0;
}

// For p=4,7 (mod 9), the cube subgroup has order t coprime to 3.
// A single exponentiation obtains a candidate and cubing it tests membership.
Roots prime9847(U p){
 if(p<=n || p%3!=1 || p%9==1)return roots_for(n,p,p);
 U t=(p-1)/3;
 U r=power(n,(t%3==1?2*t+1:t+1)/3,p);
 if(cube_mod(r,p)!=n)return {};
 U w=1;
 for(U a=2;w==1;a++)w=power(a,t,p);
 U b=mul(r,w,p);
 return {r,b,p-((r+b)%p)};
}
