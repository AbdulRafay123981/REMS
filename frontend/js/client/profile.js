(() => {
 const form=document.querySelector("#profile-form"), message=document.querySelector("#profile-message");
 const fields=["full_name","email","phone","preferred_listing_type","preferred_city","min_budget","max_budget","min_bedrooms","min_bathrooms","notes"];
 function say(text,error=false){message.textContent=text;message.style.color=error?"#c0503a":"var(--teal)";}
 function fill(profile){fields.forEach(name=>{const input=form.elements[name];if(!input)return;const value=profile[name];input.value=value===null||value===undefined?"":value;});}
 function payload(){const data={};["full_name","phone","preferred_listing_type","preferred_city","notes"].forEach(k=>{data[k]=form.elements[k].value.trim()||null;});["min_budget","max_budget","min_bedrooms","min_bathrooms"].forEach(k=>{const raw=form.elements[k].value;data[k]=raw===""?null:Number(raw);});return data;}
 async function load(){try{const user=await REMSAuth.refresh();if(!user||!user.roles.includes("buyer")){say("Buyer access required.",true);form.hidden=true;return;}fill(await REMSApi.get("/api/client/profile"));}catch(e){say(e.message,true);}}
 form.addEventListener("submit",async event=>{event.preventDefault();const button=form.querySelector('[type="submit"]');button.disabled=true;try{await REMSApi.put("/api/client/profile",payload());say("Profile saved successfully.");}catch(e){say(e.message,true);}finally{button.disabled=false;}});
 load();
})();