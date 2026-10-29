/** Transfer only the retry's own focus before its loading state removes it.
 * No asynchronous completion may later take focus away from the user. */
export function focusRetrySurface(button:HTMLElement):boolean{
 if(button.ownerDocument.activeElement!==button)return false;
 const surface=button.closest<HTMLElement>('#main-workspace');
 if(!surface)return false;
 surface.focus({preventScroll:true});return true;
}
