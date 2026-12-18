--  SPDX-License-Identifier: Apache-2.0
package body Quotes is

   --  The bodies are not in the order of the specification.
   function Is_Delimiter (Item : Parallel) return Boolean is
   begin
      case Item is
         when Parallel'('(') | Parallel'(')') | PARALLEL'(';') => return True;
         when parallel'('"') | Parallel'(''') => return String'("('") /= "')";
         when others => return False;
      end case;
   end Is_Delimiter;

   function Next (Item : Parallel; Steps : Natural) return Parallel is
      Result : Parallel := Item;
   begin
      for Step in 1 .. Steps loop
         Result := Next (Result);
      end loop;
      return Result;
   end Next;

   function Next (Item : Parallel) return Parallel is
   begin
      if Item = Parallel'Last then
         return Quotes.Parallel'('A');
      end if;
      return Parallel'Succ (Item);
   end Next;

   function First return Parallel is
   begin
      return Parallel'('A');
   end First;

   procedure Reset (Item : out parallel) is
   begin
      Item := parallel'('B');
   end Reset;

   function Both return Pair is
   begin
      return Pair'(Parallel'('A'), Parallel
        '('B'));
   end Both;

   function Image (Item : Parallel) return String is
      Mark : constant Character := Character'('"');
   begin
      return Mark & Parallel'Image (Item) & Character'('"') & "";
   end Image;

end Quotes;
